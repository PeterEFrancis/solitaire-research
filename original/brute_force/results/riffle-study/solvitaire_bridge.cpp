// JSON-lines adapter for an unmodified Solvitaire engine.
// This adapter links to Solvitaire, licensed under GPL version 2 or later.
// It adds explicit-deal import and machine-readable move traces; no search
// implementation or dominance rule is changed.

#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <ctime>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

#include "document.h"
#include "stringbuffer.h"
#include "writer.h"
#include "input-output/input/json-parsing/rules_parser.h"
#include "solver/solver.h"

using rapidjson::Document;
using rapidjson::Value;

static std::string card_name(unsigned id, bool hidden = false) {
    static const char suits[] = "CDSH";
    static const char* ranks[] = {"A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"};
    char suit = suits[id / 13];
    if (hidden) suit = static_cast<char>(suit - 'A' + 'a');
    return std::string(ranks[id % 13]) + suit;
}

static Document explicit_deal(const Value& input) {
    if (!input.IsArray() || input.Size() != 52) throw std::runtime_error("deal must contain 52 card ids");
    bool seen[52]{};
    for (const auto& card : input.GetArray()) {
        if (!card.IsUint() || card.GetUint() >= 52 || seen[card.GetUint()]) throw std::runtime_error("deal ids must permute 0..51");
        seen[card.GetUint()] = true;
    }
    Document deal;
    deal.SetObject();
    auto& allocator = deal.GetAllocator();
    Value tableau(rapidjson::kArrayType);
    unsigned cursor = 0;
    for (unsigned column = 1; column <= 7; ++column) {
        Value pile(rapidjson::kArrayType);
        for (unsigned row = 0; row < column; ++row) {
            const auto name = card_name(input[cursor++].GetUint(), row + 1 < column);
            pile.PushBack(Value(name.c_str(), allocator), allocator);
        }
        tableau.PushBack(pile, allocator);
    }
    deal.AddMember("tableau piles", tableau, allocator);
    Value stock(rapidjson::kArrayType);
    // Solvitaire JSON piles are bottom-to-top; canonical input stock is draw order.
    for (unsigned index = 52; index-- > 28;) {
        const auto name = card_name(input[index].GetUint());
        stock.PushBack(Value(name.c_str(), allocator), allocator);
    }
    deal.AddMember("stock", stock, allocator);
    return deal;
}

static Value state_piles(const game_state& state, Document::AllocatorType& allocator) {
    static const unsigned canonical_suits[] = {0, 3, 2, 1}; // upstream C,H,S,D -> C,D,S,H
    Value piles(rapidjson::kArrayType);
    for (const auto& stack : state.get_data()) {
        Value cards(rapidjson::kArrayType);
        for (unsigned position = stack.size(); position-- > 0;) {
            const auto card = stack[static_cast<pile::size_type>(position)];
            int id = static_cast<int>(canonical_suits[card.get_suit()] * 13 + card.get_rank());
            cards.PushBack(card.is_face_down() ? -id : id, allocator);
        }
        piles.PushBack(cards, allocator);
    }
    return piles;
}

static Document solve_request(const Document& request) {
    if (!request.IsObject() || (!request.HasMember("deal") && !request.HasMember("seed"))) throw std::runtime_error("object with deal or seed required");
    if (request.HasMember("seed") && (!request["seed"].IsInt() || request["seed"].GetInt() < 0)) throw std::runtime_error("seed must be a nonnegative 32-bit integer");
    for (const auto* name : {"timeout_ms", "cache_capacity", "cpu_timeout_ms"}) {
        if (request.HasMember(name) && !request[name].IsUint64()) throw std::runtime_error("timeout/cache capacity must be unsigned integers");
    }
    for (const auto* name : {"trace", "deal_only"}) {
        if (request.HasMember(name) && !request[name].IsBool()) throw std::runtime_error("trace/deal_only must be booleans");
    }
    Document deal;
    if (request.HasMember("deal")) deal = explicit_deal(request["deal"]);
    if (request.HasMember("allow_foundation_to_tableau") &&
        (!request["allow_foundation_to_tableau"].IsBool() || request["allow_foundation_to_tableau"].GetBool()))
        throw std::runtime_error("this study binary requires allow_foundation_to_tableau=false");
    auto rules = rules_parser::from_preset("klondike");
    rules.foundations_removable = false;
    rules.move_built_group = sol_rules::built_group_type::YES;
    game_state state = request.HasMember("deal")
        ? game_state(rules, deal, game_state::streamliner_options::NONE)
        : game_state(rules, request["seed"].GetInt(), game_state::streamliner_options::NONE);
    const std::uint64_t milliseconds = request.HasMember("timeout_ms") ? request["timeout_ms"].GetUint64() : 30000;
    const std::uint64_t cache_capacity = request.HasMember("cache_capacity") ? request["cache_capacity"].GetUint64() : 1000000;
    const bool cpu_budgeted = request.HasMember("cpu_timeout_ms");
    const std::uint64_t cpu_budget_ms = cpu_budgeted ? request["cpu_timeout_ms"].GetUint64() : 0;
    if (cpu_budgeted && cpu_budget_ms == 0) throw std::runtime_error("CPU budget must be positive");
    const bool trace_requested = request.HasMember("trace") && request["trace"].GetBool();
    Document response;
    response.SetObject();
    auto& allocator = response.GetAllocator();
    if (request.HasMember("id")) response.AddMember("id", Value(request["id"], allocator), allocator);
    if (request.HasMember("seed")) response.AddMember("seed", request["seed"].GetInt(), allocator);
    const auto initial = state_piles(state, allocator);
    Value canonical(rapidjson::kArrayType);
    for (unsigned pile = 6; pile < 13; ++pile) {
        for (const auto& card : initial[pile].GetArray()) canonical.PushBack(std::abs(card.GetInt()) - 1, allocator);
    }
    for (auto index = initial[4].Size(); index-- > 0;) canonical.PushBack(initial[4][index].GetInt() - 1, allocator);
    response.AddMember("canonical_deal", canonical, allocator);
    if (request.HasMember("deal_only") && request["deal_only"].GetBool()) {
        response.AddMember("status", "deal-only", allocator);
        response.AddMember("initial_piles", Value(initial, allocator), allocator);
        return response;
    }
    solver engine(state, cache_capacity);
    const std::clock_t cpu_started = std::clock();
    const auto wall_started = std::chrono::steady_clock::now();
    std::uint64_t search_slices = 1;
    // The upstream public run() resumes the same DFS frontier and cache after
    // TIMEOUT. Only constructor initialization resets search counters/state.
    // Short wall slices therefore permit a CPU budget without changing any
    // upstream search, move, cache or dominance implementation.
    auto result = engine.run(std::chrono::milliseconds(cpu_budgeted ? std::min<std::uint64_t>(50, milliseconds) : milliseconds));
    if (cpu_budgeted) {
        while (result.sol_type == solver::result::type::TIMEOUT) {
            const double cpu_used = 1000.0 * (std::clock() - cpu_started) / CLOCKS_PER_SEC;
            const auto wall_used = std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now() - wall_started).count();
            if (cpu_used >= cpu_budget_ms || wall_used >= static_cast<std::int64_t>(milliseconds)) break;
            const auto remaining = milliseconds - static_cast<std::uint64_t>(wall_used);
            result = engine.run(std::chrono::milliseconds(std::min<std::uint64_t>(50, remaining)));
            ++search_slices;
        }
        result.time = std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now() - wall_started);
    }
    const double cpu_milliseconds = 1000.0 * (std::clock() - cpu_started) / CLOCKS_PER_SEC;
    std::ostringstream status;
    status << result.sol_type;
    response.AddMember("status", Value(status.str().c_str(), allocator), allocator);
    response.AddMember("states_searched", result.states_searched, allocator);
    response.AddMember("unique_states_searched", result.unique_states_searched, allocator);
    response.AddMember("states_removed_from_cache", result.states_removed_from_cache, allocator);
    response.AddMember("final_cache_size", static_cast<uint64_t>(result.cache_size), allocator);
    response.AddMember("cache_capacity", cache_capacity, allocator);
    response.AddMember("elapsed_ms", result.time.count(), allocator);
    response.AddMember("solver_wall_ms", result.time.count(), allocator);
    response.AddMember("solver_cpu_ms", cpu_milliseconds, allocator);
    response.AddMember("budget_clock", Value(cpu_budgeted ? "cpu" : "wall", allocator), allocator);
    response.AddMember("search_slices", search_slices, allocator);
    if (cpu_budgeted) response.AddMember("requested_cpu_timeout_ms", cpu_budget_ms, allocator);
    response.AddMember("max_depth", result.max_depth, allocator);
    response.AddMember("streamliners", "none", allocator);
    response.AddMember("allow_foundation_to_tableau", rules.foundations_removable, allocator);
    response.AddMember("move_built_group", "all partial groups", allocator);
    response.AddMember("rules", "klondike: draw3, unlimited redeals, no foundation rollback", allocator);
    if (trace_requested && result.sol_type == solver::result::type::SOLVED) {
        response.AddMember("initial_piles", state_piles(state, allocator), allocator);
        Value moves(rapidjson::kArrayType);
        const auto frontier = engine.get_frontier();
        bool replay_legal = true;
        move previous(move::mtype::regular);
        for (const auto& node : frontier) {
            const auto& selected = node.mv;
            if (selected.type == move::mtype::null) continue;
            const auto legal = state.get_legal_moves(previous);
            const auto dominant = state.get_dominance_move();
            if (std::find(legal.begin(), legal.end(), selected) == legal.end() && !(dominant && *dominant == selected)) replay_legal = false;
            Value encoded(rapidjson::kObjectType);
            encoded.AddMember("type", static_cast<unsigned>(selected.type), allocator);
            encoded.AddMember("from", selected.from, allocator);
            encoded.AddMember("to", selected.to, allocator);
            encoded.AddMember("count", selected.count, allocator);
            encoded.AddMember("reveal", selected.reveal_move, allocator);
            encoded.AddMember("flip_waste", selected.flip_waste, allocator);
            encoded.AddMember("dominance", selected.dominance_move, allocator);
            moves.PushBack(encoded, allocator);
            state.make_move(selected);
            previous = selected;
        }
        response.AddMember("moves", moves, allocator);
        response.AddMember("final_piles", state_piles(state, allocator), allocator);
        response.AddMember("replayed_by_same_engine", replay_legal && state.is_solved(), allocator);
        response.AddMember("pile_encoding", "bottom-to-top; signed(card_id+1), negative=face-down; foundations C,H,S,D at0..3; stock4; waste5; tableau6..12", allocator);
    }
    return response;
}

int main() {
    std::string line;
    while (std::getline(std::cin, line)) {
        try {
            Document request;
            request.Parse(line.c_str());
            if (request.HasParseError()) throw std::runtime_error("invalid JSON request");
            const auto response = solve_request(request);
            rapidjson::StringBuffer buffer;
            rapidjson::Writer<rapidjson::StringBuffer> writer(buffer);
            response.Accept(writer);
            std::cout << buffer.GetString() << std::endl;
        } catch (const std::exception& error) {
            Document response;
            response.SetObject();
            response.AddMember("status", "error", response.GetAllocator());
            response.AddMember("error", Value(error.what(), response.GetAllocator()), response.GetAllocator());
            rapidjson::StringBuffer buffer;
            rapidjson::Writer<rapidjson::StringBuffer> writer(buffer);
            response.Accept(writer);
            std::cout << buffer.GetString() << std::endl;
        }
    }
}
