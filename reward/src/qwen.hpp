#pragma once
// CPU-only reference forward pass for exactly one immutable checkpoint.
// BF16 storage -> FP32 GEMMs and activations, grouped query attention, RoPE,
// RMSNorm, SwiGLU. Causal prefix sharing does not mix examples.
#include "prompts.hpp"
#include <cstdint>
#include <cstring>
#include <limits>
extern "C" void cblas_sgemm(int, int, int, int, int, int, float, const float*, int, const float*, int,
                            float, float*, int);
namespace qwen {
using F = std::vector<float>;
constexpr int H = 896, nh = 14, dh = 64, nkv = 2, KV = 128, ff = 4864, depth = 24;
struct Checkpoint {
    std::ifstream f;
    std::string header;
    uint64_t offset;
    explicit Checkpoint(const std::string& path) : f(path, std::ios::binary) {
        f.exceptions(std::ios::badbit | std::ios::failbit);
        f.seekg(0, std::ios::end);
        if (f.tellg() != 988097824)
            throw std::runtime_error("wrong model file size");
        f.seekg(0);
        uint64_t n;
        f.read(reinterpret_cast<char*>(&n), 8);
        if (n > 1000000)
            throw std::runtime_error("invalid header or not little endian");
        header.resize(n);
        f.read(header.data(), n);
        offset = 8 + n;
    }
    F read(const std::string& key, int count, int skip = 0, int expected = -1) {
        static_assert(sizeof(float) == 4);
        auto p = header.find("\"model." + key + "\":{\"dtype\":\"BF16\"");
        if (p == std::string::npos)
            throw std::runtime_error("missing tensor " + key);
        auto q = header.find("\"data_offsets\":[", p);
        if (q == std::string::npos || q > header.find('}', p))
            throw std::runtime_error("bad offsets");
        auto first = std::stoull(header.substr(q + 16));
        auto last = std::stoull(header.substr(header.find(',', q) + 1));
        if (last > 988097824 - offset || last < first ||
            last - first != 2ull * (expected < 0 ? count : expected) ||
            2ull * (count + skip) > last - first)
            throw std::runtime_error("wrong BF16 shape " + key);
        f.seekg(offset + first + 2ull * skip);
        std::vector<uint16_t> data(count);
        f.read(reinterpret_cast<char*>(data.data()), 2ull * count);
        F w(count);
        for (int i = 0; i < count; i++) {
            uint32_t z = uint32_t(data[i]) << 16;
            std::memcpy(&w[i], &z, 4);
        }
        return w;
    }
    F word(int id) { return read("embed_tokens.weight", H, id * H, 151936 * H); }
};
inline void linear(const F& x, const F& w, F& out, int in, int width, float beta = 0) {
    int n = int(x.size()) / in;
    if (int(w.size()) != in * width)
        throw std::runtime_error("shape mismatch");
    out.resize(size_t(n) * width);
    cblas_sgemm(101, 111, 112, n, width, in, 1, x.data(), in, w.data(), in, beta, out.data(), width);
}
inline void rms(const F& x, const F& scale, F& out) {
    int n = x.size() / H;
    out.resize(x.size());
#pragma omp parallel for
    for (int i = 0; i < n; i++) {
        double s = 0;
        for (int j = 0; j < H; j++)
            s += x[i * H + j] * x[i * H + j];
        float r = 1. / std::sqrt(s / H + 1.e-6);
        for (int j = 0; j < H; j++)
            out[i * H + j] = x[i * H + j] * r * scale[j];
    }
}
struct Layer {
    F norm1, norm2, Wq, Wk, Wv, Wo, bq, bk, bv, gate, up, down;
    Layer(Checkpoint& ck, int i) {
        std::string p = "layers." + std::to_string(i) + ".";
        norm1 = ck.read(p + "input_layernorm.weight", H);
        norm2 = ck.read(p + "post_attention_layernorm.weight", H);
        Wq = ck.read(p + "self_attn.q_proj.weight", H * H);
        Wk = ck.read(p + "self_attn.k_proj.weight", KV * H);
        Wv = ck.read(p + "self_attn.v_proj.weight", KV * H);
        Wo = ck.read(p + "self_attn.o_proj.weight", H * H);
        bq = ck.read(p + "self_attn.q_proj.bias", H);
        bk = ck.read(p + "self_attn.k_proj.bias", KV);
        bv = ck.read(p + "self_attn.v_proj.bias", KV);
        gate = ck.read(p + "mlp.gate_proj.weight", ff * H);
        up = ck.read(p + "mlp.up_proj.weight", ff * H);
        down = ck.read(p + "mlp.down_proj.weight", H * ff);
    }
    void forward(F& x, int prefix, int tail, const F& cs, const F& sn) const {
        F r, q, k, v, att(x.size());
        int n = x.size() / H;
        rms(x, norm1, r);
        linear(r, Wq, q, H, H);
        linear(r, Wk, k, H, KV);
        linear(r, Wv, v, H, KV);
#pragma omp parallel for
        for (int i = 0; i < n; i++) {
            int pos = i < prefix ? i : prefix + (i - prefix) % tail;
            for (int j = 0; j < H; j++)
                q[i * H + j] += bq[j];
            for (int j = 0; j < KV; j++) {
                k[i * KV + j] += bk[j];
                v[i * KV + j] += bv[j];
            }
            for (int h = 0; h < nh + nkv; h++) {
                float* arr = h < nh ? q.data() + i * H + h * dh : k.data() + i * KV + (h - nh) * dh;
                for (int j = 0; j < dh / 2; j++) {
                    float c = cs[pos * (dh / 2) + j], s = sn[pos * (dh / 2) + j];
                    float a = arr[j], b = arr[j + dh / 2];
                    arr[j] = a * c - b * s;
                    arr[j + dh / 2] = b * c + a * s;
                }
            }
        }
#pragma omp parallel for
        for (int i = 0; i < n; i++)
            for (int h = 0; h < nh; h++) {
                int last = i < prefix ? i : prefix + (i - prefix) % tail, start = i - last,
                    g = (h / (nh / nkv)) * dh;
                float score[128], mx = -std::numeric_limits<float>::infinity();
                const float* qi = q.data() + i * H + h * dh;
                for (int t = 0; t <= last; t++) {
                    auto key = k.data() + (t < prefix ? t : t + start) * KV + g;
                    float s = 0;
#pragma omp simd reduction(+ : s)
                    for (int j = 0; j < dh; j++)
                        s += qi[j] * key[j];
                    score[t] = .125f * s;
                    mx = std::max(mx, score[t]);
                }
                float sum = 0;
                for (int t = 0; t <= last; t++) {
                    score[t] = std::exp(score[t] - mx);
                    sum += score[t];
                }
                float* o = att.data() + i * H + h * dh;
                for (int t = 0; t <= last; t++) {
                    auto val = v.data() + (t < prefix ? t : t + start) * KV + g;
                    float w = score[t] / sum;
#pragma omp simd
                    for (int j = 0; j < dh; j++)
                        o[j] += w * val[j];
                }
            }
        linear(att, Wo, x, H, H, 1);
        rms(x, norm2, r);
        F a, b;
        linear(r, gate, a, H, ff);
        linear(r, up, b, H, ff);
#pragma omp parallel for
        for (int i = 0; i < n * ff; i++)
            a[i] = a[i] / (1.f + std::exp(-a[i])) * b[i];
        linear(a, down, x, ff, H, 1);
    }
};
struct Model {
    Checkpoint ck;
    std::vector<Layer> layers;
    F norm, weights;
    explicit Model(const std::string& path) : ck(path) {
        layers.reserve(depth);
        for (int i = 0; i < depth; i++)
            layers.emplace_back(ck, i);
        norm = ck.read("norm.weight", H);
        for (int id : prompt::letters) {
            auto w = ck.word(id);
            weights.insert(weights.end(), w.begin(), w.end());
        }
    }
    std::vector<F> encode(const std::vector<Case>& all, int alt) {
        const int pre = alt == 0 ? 82 : alt == 1 ? 87 : 88;
        if (all.empty() || all.size() > 512)
            throw std::runtime_error("invalid batch");
        const auto ex = prompt::tokens(all[0], alt);
        int length = ex.size(), tail = length - pre;
        if (length > 128)
            throw std::runtime_error("sequence too long");
        F cs(length * 32), sn(length * 32);
        for (int i = 0; i < length; i++)
            for (int j = 0; j < 32; j++) {
                float angle = i * float(std::pow(1000000., -j / 32.));
                cs[32 * i + j] = std::cos(angle);
                sn[32 * i + j] = std::sin(angle);
            }
        F x;
        x.reserve((pre + tail * all.size()) * H);
        auto add = [&](int id) {
            auto w = ck.word(id);
            x.insert(x.end(), w.begin(), w.end());
        };
        for (int j = 0; j < pre; j++)
            add(ex[j]);
        for (auto c : all) {
            auto ids = prompt::tokens(c, alt);
            for (int j = pre; j < length; j++)
                add(ids[j]);
        }
        for (const auto& layer : layers)
            layer.forward(x, pre, tail, cs, sn);
        F last(all.size() * H), h, logits;
        for (size_t i = 0; i < all.size(); i++)
            std::copy_n(x.data() + (pre + tail * (i + 1) - 1) * H, H, last.data() + i * H);
        rms(last, norm, h);
        linear(h, weights, logits, H, actions);
        std::vector<F> ans;
        for (size_t i = 0; i < all.size(); i++) {
            F v(logits.begin() + i * actions, logits.begin() + (i + 1) * actions);
            v.insert(v.end(), h.begin() + i * H, h.begin() + (i + 1) * H);
            ans.push_back(std::move(v));
        }
        return ans;
    }
};
} // namespace qwen
