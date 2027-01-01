// What Blueprint and Brainstorm would copy, for one shop or move row (notes/decisions/v3/copier_facts/design.md).
// The PyTorch twin is scripts/v3_copier.py, whose docstring defines the numbers; tests/test_v3_copier.py holds the two equal.
// Reads only what the network already sees: the 16 held-joker rows of `move_jokers`. A face-down joker has no identity there.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>

namespace copier {

constexpr int JOKERS = 16;      // held-joker rows
constexpr int JW = 15;          // numbers per joker row: 0 = center key / n_keys, 8 = debuffed
constexpr int FEAT = 2 + JW;    // members / 8, copying nothing / 8, sum of the members' rows
constexpr int EMB = 8;
constexpr int IN = FEAT + EMB;  // plus the sum of the members' key embeddings (read only)
constexpr int NOTHING = -1, UNKNOWN = -2;

struct Table {
    const uint8_t* compat;      // (n_keys + 1,) 1 = the game's blueprint_compat
    int n_keys, blueprint, brainstorm;
};

struct Board {
    int n = 0;
    int id[JOKERS];
    bool debuff[JOKERS];
};

inline Board read_board(const float* mj, float entity_count, const Table& t) {
    Board b;
    int last = 0;
    for (int j = 0; j < JOKERS; j++) {
        const float* r = mj + j * JW;
        b.id[j] = std::min(std::max((int)lrintf(r[0] * (float)t.n_keys), 0), t.n_keys);
        b.debuff[j] = r[8] > 0.5f;
        for (int c = 0; c < JW; c++) if (r[c] != 0.0f) { last = j + 1; break; }
    }
    b.n = std::min(std::max((int)lrintf(entity_count), last), JOKERS);
    return b;
}

// The joker slot `start` ends up copying (a joker that is no copier stands for itself), NOTHING or UNKNOWN.
inline int resolve(const Board& b, int start, const Table& t) {
    int cur = start;
    for (int hop = 0; hop <= b.n + 1; hop++) {
        if (b.debuff[cur]) return NOTHING;
        const int k = b.id[cur];
        if (k == 0) return UNKNOWN;
        if (k == t.blueprint) { if (cur + 1 >= b.n) return NOTHING; cur += 1; }
        else if (k == t.brainstorm) { if (cur == 0) return NOTHING; cur = 0; }
        else return t.compat[k] ? cur : NOTHING;
    }
    return NOTHING;
}

// Writes feat[FEAT] and keys[JOKERS] (0 = none). Returns false, and writes zeros, when the row has no facts.
inline bool pool(const float* mj, const Board& b, const int* targets, int n_targets, float* feat, int32_t* keys) {
    std::memset(feat, 0, FEAT * sizeof(float));
    std::memset(keys, 0, JOKERS * sizeof(int32_t));
    bool in[JOKERS] = {false};
    int members = 0, nothing = 0;
    for (int i = 0; i < n_targets; i++) {
        if (targets[i] == NOTHING) nothing++;
        else if (targets[i] >= 0) in[targets[i]] = true;
    }
    for (int j = 0; j < JOKERS; j++) {
        if (!in[j]) continue;
        members++;
        keys[j] = b.id[j];
        for (int c = 0; c < JW; c++) feat[2 + c] += mj[j * JW + c];
    }
    feat[0] = (float)members / 8.0f;
    feat[1] = (float)nothing / 8.0f;
    return members > 0 || nothing > 0;
}

// A shop row. `row` is its shop_base row; `key` its center key.
inline bool shop_facts(const float* mj, const Board& b, const float* row, int key, const Table& t, float* feat, int32_t* keys) {
    int targets[JOKERS], n = 0;
    if (key == t.blueprint || key == t.brainstorm) {
        if (row[3] > 0.5f || row[9] > 0.5f) {                       // BuyCard, PickPackCard
            for (int j = 0; j < b.n; j++) targets[n++] = resolve(b, j, t);
        } else if (row[4] > 0.5f) {                                 // SellJoker
            const int e = (int)lrintf(row[59] * 10.0f) - 1;
            if (e >= 0 && e < b.n) targets[n++] = resolve(b, e, t);
        }
    }
    return pool(mj, b, targets, n, feat, keys);
}

// A move row: kind 1 (move a joker), 2 (which one), 3 (to this slot); fr and to are one-based.
inline bool move_facts(const float* mj, const Board& b, int kind, int fr, int to, const Table& t, float* feat, int32_t* keys) {
    Board m = b;
    int slot[JOKERS];
    for (int j = 0; j < JOKERS; j++) slot[j] = j;
    bool ok = true;
    if (kind == 3) {
        ok = fr >= 1 && fr <= b.n && to >= 1 && to <= b.n;
        if (ok) {
            const int f = fr - 1, g = to - 1;
            if (f < g) std::rotate(slot + f, slot + f + 1, slot + g + 1);
            else std::rotate(slot + g, slot + f, slot + f + 1);
            for (int j = 0; j < JOKERS; j++) { m.id[j] = b.id[slot[j]]; m.debuff[j] = b.debuff[slot[j]]; }
        }
    }
    int targets[JOKERS], n = 0;
    for (int j = 0; ok && j < m.n; j++) {
        if (m.id[j] != t.blueprint && m.id[j] != t.brainstorm) continue;
        const int r = resolve(m, j, t);
        targets[n++] = r >= 0 ? slot[r] : r;
    }
    return pool(mj, b, targets, n, feat, keys);
}

// in[IN] = feat, then the sum of the members' rows of `emb` (n_keys + 1, EMB)
inline void input(const float* feat, const int32_t* keys, const float* emb, float* in) {
    std::memcpy(in, feat, FEAT * sizeof(float));
    std::memset(in + FEAT, 0, EMB * sizeof(float));
    for (int j = 0; j < JOKERS; j++)
        if (keys[j]) for (int c = 0; c < EMB; c++) in[FEAT + c] += emb[(size_t)keys[j] * EMB + c];
}

// h[hw] += w (hw, IN) @ in[IN]
inline void add(const float* w, const float* in, int hw, float* h) {
    for (int i = 0; i < hw; i++) {
        float s = 0.0f;
        for (int c = 0; c < IN; c++) s += w[(size_t)i * IN + c] * in[c];
        h[i] += s;
    }
}

}  // namespace copier
