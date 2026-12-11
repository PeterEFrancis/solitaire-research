// Independent foundation-only game simulator. No braid recurrence is used.
// clang++ -std=c++17 -O3 -pthread foundation_audit.cpp -o /tmp/foundation_audit
#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <numeric>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>

struct SplitMix64 {
    uint64_t state;
    uint64_t next() {
        uint64_t z = (state += 0x9e3779b97f4a7c15ULL);
        z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
        z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
        return z ^ (z >> 31);
    }
    uint64_t bounded(uint64_t bound) {
        const uint64_t threshold = -bound % bound;
        for (;;) {
            uint64_t value = next();
            if (value >= threshold) return value % bound;
        }
    }
};

bool foundation_only_win(const std::vector<int>& deal, int ranks,
                         int suits, int columns) {
    std::array<int, 64> location{};
    std::array<int, 64> depth{};
    std::array<int, 64> remaining{};
    std::array<int, 64> foundation{};
    location.fill(-1);
    int cursor = 0;
    for (int column = 0; column < columns; ++column) {
        remaining[column] = std::min(column + 1, int(deal.size()) - cursor);
        for (int row = 0; row < remaining[column]; ++row) {
            location[deal[cursor]] = column;
            depth[deal[cursor]] = row;
            ++cursor;
        }
    }
    int played = 0;
    bool changed = true;
    while (changed) {
        changed = false;
        for (int suit = 0; suit < suits; ++suit) {
            while (foundation[suit] < ranks) {
                const int card = suit * ranks + foundation[suit];
                const int column = location[card];
                if (column >= 0) {
                    if (depth[card] != remaining[column] - 1) break;
                    --remaining[column];
                }
                ++foundation[suit];
                ++played;
                changed = true;
            }
        }
    }
    return played == int(deal.size());
}

int main(int argc, char** argv) {
    uint64_t games = 1000000;
    uint64_t seed = 2026112007;
    int threads = 8, ranks = 13, suits = 4, columns = 7;
    bool exhaustive = false;
    for (int index = 1; index < argc; ++index) {
        std::string flag = argv[index];
        if (flag == "--exhaustive") { exhaustive = true; continue; }
        if (++index >= argc) throw std::runtime_error("missing option value");
        const std::string value = argv[index];
        if (flag == "--games") games = std::stoull(value);
        else if (flag == "--seed") seed = std::stoull(value);
        else if (flag == "--threads") threads = std::stoi(value);
        else if (flag == "--n") ranks = std::stoi(value);
        else if (flag == "--suits") suits = std::stoi(value);
        else if (flag == "--columns") columns = std::stoi(value);
        else throw std::runtime_error("unknown option");
    }
    if (ranks < 1 || suits < 1 || ranks * suits > 64 || columns < 0 ||
        columns > 64 || threads < 1 || !games) throw std::runtime_error("invalid configuration");
    auto started = std::chrono::steady_clock::now();
    uint64_t wins = 0;
    if (exhaustive) {
        if (ranks * suits > 10) throw std::runtime_error("exhaustive audit is limited to ten cards");
        std::vector<int> deal(ranks * suits);
        std::iota(deal.begin(), deal.end(), 0);
        games = 0;
        do {
            wins += foundation_only_win(deal, ranks, suits, columns);
            ++games;
        } while (std::next_permutation(deal.begin(), deal.end()));
    } else {
        std::vector<uint64_t> worker_wins(threads);
        std::vector<uint64_t> worker_seeds(threads);
        SplitMix64 seed_random{seed};
        for (auto& worker_seed : worker_seeds) worker_seed = seed_random.next();
        std::vector<std::thread> workers;
        for (int worker = 0; worker < threads; ++worker) {
            workers.emplace_back([&, worker]() {
                SplitMix64 random{worker_seeds[worker]};
                std::vector<int> deal(ranks * suits);
                const uint64_t count = games / threads + (uint64_t(worker) < games % threads);
                uint64_t accepted = 0;
                for (uint64_t index = 0; index < count; ++index) {
                    std::iota(deal.begin(), deal.end(), 0);
                    for (size_t end = deal.size(); end > 1; --end)
                        std::swap(deal[end - 1], deal[random.bounded(end)]);
                    accepted += foundation_only_win(deal, ranks, suits, columns);
                }
                worker_wins[worker] = accepted;
            });
        }
        for (auto& worker : workers) worker.join();
        wins = std::accumulate(worker_wins.begin(), worker_wins.end(), uint64_t(0));
    }
    const double elapsed = std::chrono::duration<double>(std::chrono::steady_clock::now() - started).count();
    std::cout.precision(17);
    std::cout << "{\n  \"n\": " << ranks << ",\n  \"suits\": " << suits
              << ",\n  \"columns\": " << columns << ",\n  \"games\": " << games
              << ",\n  \"wins\": " << wins << ",\n  \"rate\": " << double(wins) / games
              << ",\n  \"seed\": " << seed << ",\n  \"threads\": " << threads
              << ",\n  \"exhaustive\": " << (exhaustive ? "true" : "false")
              << ",\n  \"shuffle\": \"SplitMix64-derived worker seeds plus rejection-sampled Fisher-Yates\""
              << ",\n  \"elapsed_seconds\": " << elapsed << "\n}\n";
}
