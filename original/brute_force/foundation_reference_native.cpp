// Independent positive counting for foundation-only Klondike deal families.
//
// This ports the forbidden-matching recursion from foundation_reference.py,
// following de Ruiter (2012), section 5.4. It does not use the alternating
// generating-function recurrence. All source/destination cards and piles are
// labeled; normalization only identifies bijective residual counting problems.
//
// Scope: at most 27 cards, six source piles of height at most seven, and four
// destination piles of height at most thirteen. The packed state has 42 source
// bits plus 16 destination bits. Counts use checked unsigned 128-bit arithmetic.

#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <limits>
#include <numeric>
#include <sstream>
#include <stdexcept>
#include <string>
#include <sys/resource.h>
#include <unordered_map>
#include <vector>

using Count = unsigned __int128;
using Rows = std::array<std::uint8_t, 6>;
using Destination = std::array<std::uint8_t, 4>;

static constexpr Count MAX_COUNT = ~Count(0);

static std::string decimal(Count value) {
    if (!value) return "0";
    std::string result;
    while (value) {
        result.push_back(static_cast<char>('0' + value % 10));
        value /= 10;
    }
    std::reverse(result.begin(), result.end());
    return result;
}

static Count checked_add(Count left, Count right) {
    if (left > MAX_COUNT - right) throw std::overflow_error("128-bit addition overflow");
    return left + right;
}

static Count checked_multiply(Count left, Count right) {
    if (right && left > MAX_COUNT / right) throw std::overflow_error("128-bit multiplication overflow");
    return left * right;
}

static std::uint64_t rss_bytes() {
    rusage usage{};
    getrusage(RUSAGE_SELF, &usage);
#ifdef __APPLE__
    return static_cast<std::uint64_t>(usage.ru_maxrss);
#else
    return static_cast<std::uint64_t>(usage.ru_maxrss) * 1024;
#endif
}

static std::uint16_t destination_code(const Destination& destination) {
    std::uint16_t code = 0;
    for (unsigned index = 0; index < 4; ++index) code |= std::uint16_t(destination[index]) << (4 * index);
    return code;
}

static std::uint64_t rows_code(const Rows& rows) {
    std::uint64_t code = 0;
    for (unsigned index = 0; index < 6; ++index) code |= std::uint64_t(rows[index]) << (7 * index);
    return code;
}

class LimitExceeded : public std::runtime_error {
public:
    using std::runtime_error::runtime_error;
};

struct Stats {
    std::uint64_t states_started = 0;
    std::uint64_t cache_hits = 0;
    std::uint64_t cached_states = 0;
    std::uint64_t maximum_rss_bytes = 0;
    double elapsed_seconds = 0;
};

class PositiveCounter {
public:
    explicit PositiveCounter(std::uint64_t maximum_states, std::uint64_t maximum_memory_bytes)
        : maximum_states_(maximum_states), maximum_memory_bytes_(maximum_memory_bytes),
          started_(std::chrono::steady_clock::now()) {
        if (!maximum_states || !maximum_memory_bytes) throw std::invalid_argument("positive resource limits required");
        factorial_[0] = 1;
        for (unsigned index = 1; index <= 27; ++index) factorial_[index] = factorial_[index - 1] * index;
        std::array<std::uint8_t, 4> order{0, 1, 2, 3};
        do {
            orders_.push_back(order);
            std::array<std::uint8_t, 16> mapping{};
            for (unsigned mask = 0; mask < 16; ++mask) {
                for (unsigned index = 0; index < 4; ++index) {
                    if (mask & (1U << order[index])) mapping[mask] |= 1U << index;
                }
            }
            mask_maps_.push_back(mapping);
        } while (std::next_permutation(order.begin(), order.end()));
        memo_.max_load_factor(0.85f);
        memo_.reserve(static_cast<std::size_t>(std::min<std::uint64_t>(maximum_states_, 1'000'000)));
    }

    Count count(const std::vector<unsigned>& source, const std::vector<unsigned>& destination) {
        if (source.size() > 6 || destination.size() > 4) throw std::invalid_argument("at most six source and four destination piles");
        Rows rows{};
        Destination final{};
        unsigned source_total = 0;
        unsigned destination_total = 0;
        for (unsigned index = 0; index < source.size(); ++index) {
            if (source[index] > 7) throw std::invalid_argument("source heights must be at most seven");
            rows[index] = static_cast<std::uint8_t>(source[index] << 4);
            source_total += source[index];
        }
        for (unsigned index = 0; index < destination.size(); ++index) {
            if (destination[index] > 13) throw std::invalid_argument("destination heights must be at most thirteen");
            final[index] = static_cast<std::uint8_t>(destination[index]);
            destination_total += destination[index];
        }
        if (source_total > 27 || destination_total > 27) throw std::invalid_argument("reference count is limited to 27 cards");
        if (source_total != destination_total) return 0;
        return search(rows, final);
    }

    Stats stats() const {
        Stats result = stats_;
        result.cached_states = memo_.size();
        result.maximum_rss_bytes = std::max(result.maximum_rss_bytes, rss_bytes());
        result.elapsed_seconds = std::chrono::duration<double>(std::chrono::steady_clock::now() - started_).count();
        return result;
    }

private:
    std::uint64_t canonical_key(Rows& rows, Destination& destination) {
        const std::uint16_t original = destination_code(destination);
        auto& allowed = destination_permutations_[original];
        if (!allowed) {
            Destination ordered = destination;
            std::sort(ordered.begin(), ordered.end());
            sorted_destinations_[original] = destination_code(ordered);
            for (unsigned permutation = 0; permutation < orders_.size(); ++permutation) {
                bool matches = true;
                for (unsigned index = 0; index < 4; ++index) {
                    if (destination[orders_[permutation][index]] != ordered[index]) {
                        matches = false;
                        break;
                    }
                }
                if (matches) allowed |= 1U << permutation;
            }
        }
        std::sort(destination.begin(), destination.end());
        bool any_restriction = false;
        for (auto row : rows) any_restriction = any_restriction || (row & 15);
        if (!any_restriction) {
            std::sort(rows.begin(), rows.end());
            return rows_code(rows) | (std::uint64_t(sorted_destinations_[original]) << 42);
        }
        std::uint64_t best = std::numeric_limits<std::uint64_t>::max();
        Rows best_rows{};
        for (unsigned permutation = 0; permutation < orders_.size(); ++permutation) {
            if (!(allowed & (1U << permutation))) continue;
            Rows candidate{};
            for (unsigned index = 0; index < 6; ++index) {
                candidate[index] = (rows[index] & 0x70U) | mask_maps_[permutation][rows[index] & 15];
            }
            std::sort(candidate.begin(), candidate.end());
            const auto code = rows_code(candidate);
            if (code < best) {
                best = code;
                best_rows = candidate;
            }
        }
        rows = best_rows;
        return best | (std::uint64_t(sorted_destinations_[original]) << 42);
    }

    void check_limits() {
        if (stats_.states_started >= maximum_states_) throw LimitExceeded("memo state limit reached");
        if ((stats_.states_started & 0xFFFFU) == 0) {
            stats_.maximum_rss_bytes = std::max(stats_.maximum_rss_bytes, rss_bytes());
            if (stats_.maximum_rss_bytes >= maximum_memory_bytes_) throw LimitExceeded("process memory guard reached");
        }
    }

    Count search(Rows rows, Destination destination) {
        const auto key = canonical_key(rows, destination);
        const auto found = memo_.find(key);
        if (found != memo_.end()) {
            ++stats_.cache_hits;
            return found->second;
        }
        check_limits();
        ++stats_.states_started;
        Count result = 0;
        unsigned total = 0;
        unsigned active_count = 0;
        unsigned last_destination = 0;
        for (unsigned column = 0; column < 4; ++column) {
            total += destination[column];
            if (destination[column]) {
                ++active_count;
                last_destination = column;
            }
        }
        if (!total) {
            result = 1;
        } else if (active_count == 1) {
            Count denominator = 1;
            for (auto row : rows) denominator *= factorial_[row >> 4];
            const unsigned bit = 1U << last_destination;
            for (auto row : rows) {
                const auto height = row >> 4;
                if (height && !(row & bit)) result += factorial_[total - 1] * height / denominator;
            }
        } else {
            for (unsigned index = 0; index < 6; ++index) {
                if (!(rows[index] >> 4)) continue;
                for (unsigned column = 0; column < 4; ++column) {
                    const unsigned bit = 1U << column;
                    if (!destination[column] || (rows[index] & bit)) continue;
                    Rows child = rows;
                    Destination next_destination = destination;
                    --next_destination[column];
                    for (auto& row : child) row &= static_cast<std::uint8_t>(~bit);
                    child[index] = static_cast<std::uint8_t>(((rows[index] >> 4) - 1) << 4);
                    result = checked_add(result, search(child, next_destination));
                    // Exclude this exact current source-card/slot pair from
                    // subsequent branches until one endpoint is consumed.
                    rows[index] |= bit;
                }
            }
        }
        memo_.emplace(key, result);
        return result;
    }

    std::uint64_t maximum_states_;
    std::uint64_t maximum_memory_bytes_;
    std::chrono::steady_clock::time_point started_;
    Stats stats_;
    std::array<Count, 28> factorial_{};
    std::vector<std::array<std::uint8_t, 4>> orders_;
    std::vector<std::array<std::uint8_t, 16>> mask_maps_;
    std::array<std::uint32_t, 65536> destination_permutations_{};
    std::array<std::uint16_t, 65536> sorted_destinations_{};
    std::unordered_map<std::uint64_t, Count> memo_;
};

static std::vector<unsigned> parse_shape(const std::string& input) {
    std::vector<unsigned> result;
    std::istringstream stream(input);
    std::string part;
    while (std::getline(stream, part, ',')) {
        if (part.empty()) continue;
        if (part.front() == '-') throw std::invalid_argument("negative height");
        std::size_t consumed = 0;
        const auto value = std::stoul(part, &consumed);
        if (consumed != part.size() || value > 27) throw std::invalid_argument("invalid height");
        result.push_back(static_cast<unsigned>(value));
    }
    return result;
}

static std::string shape_json(const std::vector<unsigned>& shape) {
    std::ostringstream result;
    result << '[';
    for (unsigned index = 0; index < shape.size(); ++index) {
        if (index) result << ',';
        result << shape[index];
    }
    result << ']';
    return result.str();
}

static std::uint64_t binomial13(unsigned chosen) {
    std::uint64_t result = 1;
    for (unsigned index = 1; index <= chosen; ++index) result = result * (14 - index) / index;
    return result;
}

static std::uint64_t shape_weight(const std::vector<unsigned>& shape) {
    static constexpr unsigned factorial[]{1, 1, 2, 6, 24};
    unsigned frequency_factorial = 1;
    for (unsigned begin = 0; begin < shape.size();) {
        unsigned end = begin + 1;
        while (end < shape.size() && shape[end] == shape[begin]) ++end;
        frequency_factorial *= factorial[end - begin];
        begin = end;
    }
    std::uint64_t weight = 24 / frequency_factorial;
    for (auto height : shape) weight *= binomial13(height);
    return weight;
}

static void stats_json(std::ostream& output, const Stats& stats) {
    output << "{\"states_started\":" << stats.states_started
           << ",\"cache_hits\":" << stats.cache_hits
           << ",\"cached_states\":" << stats.cached_states
           << ",\"maximum_rss_bytes\":" << stats.maximum_rss_bytes
           << ",\"elapsed_seconds\":" << stats.elapsed_seconds << '}';
}

int main(int argc, char** argv) {
    try {
        std::uint64_t maximum_states = 20'000'000;
        std::uint64_t maximum_memory_mb = 8192;
        std::vector<unsigned> source{2, 3, 4, 5, 6, 7};
        std::vector<unsigned> destination;
        std::string output_path;
        for (int index = 1; index < argc; ++index) {
            const std::string option = argv[index];
            if (option == "--standard") continue;
            if (index + 1 >= argc) throw std::invalid_argument("option requires a value: " + option);
            const std::string value = argv[++index];
            if (option == "--max-states") maximum_states = std::stoull(value);
            else if (option == "--max-memory-mb") maximum_memory_mb = std::stoull(value);
            else if (option == "--source") source = parse_shape(value);
            else if (option == "--destination") destination = parse_shape(value);
            else if (option == "--output") output_path = value;
            else throw std::invalid_argument("unknown option: " + option);
        }
        if (destination.empty() && source != std::vector<unsigned>({2, 3, 4, 5, 6, 7})) {
            throw std::invalid_argument("standard mode requires source 2,3,4,5,6,7");
        }
        PositiveCounter counter(maximum_states, maximum_memory_mb * 1024 * 1024);
        std::ostringstream output;
        output << "{\"method\":\"native positive forbidden matching\",\"source\":"
               << shape_json(source) << ",\"max_states\":" << maximum_states
               << ",\"max_memory_mb\":" << maximum_memory_mb << ",\"coefficients\":[";
        bool first = true;
        Count weighted_total = 0;
        unsigned completed = 0;
        bool limited = false;
        std::string reason;
        const auto append = [&](const std::vector<unsigned>& shape, bool weighted) {
            const Count count = counter.count(source, shape);
            const std::uint64_t weight = weighted ? shape_weight(shape) : 1;
            weighted_total = checked_add(weighted_total, checked_multiply(count, weight));
            if (!first) output << ',';
            first = false;
            output << "{\"destination\":" << shape_json(shape)
                   << ",\"count\":\"" << decimal(count) << "\",\"weight\":\"" << weight << "\"}";
            ++completed;
            const auto stats = counter.stats();
            std::cerr << "completed " << completed << " destination " << shape_json(shape)
                      << "; states " << stats.cached_states << "; rss "
                      << stats.maximum_rss_bytes / (1024 * 1024) << " MiB; "
                      << stats.elapsed_seconds << "s\n";
        };
        try {
            if (!destination.empty()) {
                append(destination, false);
            } else {
                for (unsigned a = 0; a <= 6; ++a) {
                    for (unsigned b = a; b <= 13; ++b) {
                        for (unsigned c = b; c <= 13; ++c) {
                            if (a + b + c > 27) continue;
                            const unsigned d = 27 - a - b - c;
                            if (d >= c && d <= 13) append({a, b, c, d}, true);
                        }
                    }
                }
            }
        } catch (const LimitExceeded& error) {
            limited = true;
            reason = error.what();
        }
        output << "],\"completed_shapes\":" << completed
               << ",\"weighted_total\":\"" << decimal(weighted_total)
               << "\",\"status\":\"" << (limited ? "resource_limit" : "complete") << '"';
        if (limited) output << ",\"reason\":\"" << reason << '"';
        output << ",\"stats\":";
        stats_json(output, counter.stats());
        output << "}\n";
        if (!output_path.empty()) {
            std::ofstream file(output_path);
            if (!file) throw std::runtime_error("cannot open output path");
            file << output.str();
        }
        std::cout << output.str();
        return limited ? 2 : 0;
    } catch (const std::exception& error) {
        std::cerr << "error: " << error.what() << '\n';
        return 1;
    }
}
