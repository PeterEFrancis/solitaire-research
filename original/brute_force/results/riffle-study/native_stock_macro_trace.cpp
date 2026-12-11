#define main historical_main
#include "native_solver_trace_engine.cpp"
#undef main
#include "document.h"
#include "stringbuffer.h"
#include "writer.h"
#include <limits>
#include <stdexcept>
#include <ctime>
using rapidjson::Document;
using rapidjson::Value;
using Primitive=std::array<unsigned,3>;
constexpr size_t NO_PARENT=std::numeric_limits<size_t>::max();
struct Pending {State state;size_t parent;Primitive movement;unsigned draws;};
struct History {size_t parent;Primitive movement;unsigned draws;};
struct MacroCandidate {int score;State state;Primitive movement;unsigned draws;};
static Primitive primitive(const State& old,const State& next) {
 for(unsigned suit=0;suit<4;++suit) if(next.foundations[suit]>old.foundations[suit]) {
  unsigned card=13*suit+old.foundations[suit];
  if(next.waste_size<old.waste_size) return {0,suit+1,card};
  for(unsigned p=0;p<7;++p) if(next.tableau[p].size<old.tableau[p].size) return {p+5,suit+1,card};
  throw std::runtime_error("cannot identify foundation source");
 }
 unsigned source=NO_PARENT,destination=NO_PARENT;
 for(unsigned p=0;p<7;++p) {
  if(next.tableau[p].size<old.tableau[p].size) source=p;
  if(next.tableau[p].size>old.tableau[p].size) destination=p;
 }
 if(destination!=unsigned(NO_PARENT)) {
  if(next.waste_size<old.waste_size) return {0,destination+5,unsigned(card_id(old.waste[old.waste_size-1]))};
  if(source!=unsigned(NO_PARENT)) return {source+5,destination+5,unsigned(card_id(old.tableau[source].cards[next.tableau[source].size]))};
  throw std::runtime_error("cannot identify tableau source");
 }
 if(next.stock_size!=old.stock_size || next.waste_size!=old.waste_size) return {0,0,0};
 throw std::runtime_error("cannot identify primitive move");
}

// Exact closure of draw-three/recycle-only actions. Stock/waste states are
// physical: no suit, rank, card-removal, or stock-order relaxation is used.
static void stock_macro_successors(Solver& solver,const State& state,std::vector<MacroCandidate>& result) {
 result.clear();
 std::vector<Candidate> ordinary;
 solver.generate_successors(state,ordinary,true);
 bool forced_tableau=false;
 for(int p=0;p<solver.tableau_count_;++p) {
  const auto& pile=state.tableau[p];
  if(pile.size && solver.can_foundation(state,pile.cards[pile.size-1]) && solver.safe_foundation(state,pile.cards[pile.size-1])) {forced_tableau=true;break;}
 }
 for(auto& candidate:ordinary) {
  auto movement=primitive(state,candidate.state);
  if(movement[0]>=5) result.push_back({candidate.score,std::move(candidate.state),movement,0});
 }
 if(forced_tableau) return;
 State orbit=state;
 std::unordered_set<Key,KeyHash> seen;
 seen.reserve(32);
 unsigned draws=0;
 while(seen.insert(solver.position_key(orbit,false)).second) {
  if(orbit.waste_size) {
   uint8_t card=orbit.waste[orbit.waste_size-1];
   if(solver.can_foundation(orbit,card)) {
    State next=orbit;--next.waste_size;++next.foundations[solver.suit(card)];
    result.push_back({200,std::move(next),{0,unsigned(solver.suit(card)+1),unsigned(card_id(card))},draws});
   }
   bool empty_used=false;
   for(unsigned destination=0;destination<unsigned(solver.tableau_count_);++destination) {
    if(!solver.can_build(card,orbit.tableau[destination])) continue;
    if(orbit.tableau[destination].size==0) {if(empty_used)continue;empty_used=true;}
    State next=orbit;--next.waste_size;next.tableau[destination].cards[next.tableau[destination].size++]=card;
    result.push_back({40,std::move(next),{0,destination+5,unsigned(card_id(card))},draws});
   }
  }
  if(orbit.stock_size) {
   int count=std::min(solver.draw_count_,int(orbit.stock_size));
   for(int i=0;i<count;++i) orbit.waste[orbit.waste_size++]=make_face_up(orbit.stock[--orbit.stock_size]);
  } else if(orbit.waste_size) {
   orbit.stock_size=orbit.waste_size;
   for(int i=0;i<orbit.waste_size;++i) orbit.stock[i]=make_face_down(orbit.waste[orbit.waste_size-1-i]);
   orbit.waste_size=0;orbit.recycles=0;
  } else break;
  ++draws;
 }
}

static Document solve(const Document& request) {
 if(!request.IsObject() || !request.HasMember("deal") || !request["deal"].IsArray() || request["deal"].Size()!=52) throw std::runtime_error("deal must contain52 unique canonical IDs");
 std::vector<uint8_t> cards;std::array<bool,52> seen{};
 for(const auto& c:request["deal"].GetArray()) {
  if(!c.IsUint() || c.GetUint()>=52 || seen[c.GetUint()]) throw std::runtime_error("deal must permute0..51");
  cards.push_back(c.GetUint());seen[c.GetUint()]=true;
 }
 if(request.HasMember("node_limit") && !request["node_limit"].IsUint64()) throw std::runtime_error("node_limit must be unsigned");
 uint64_t limit=request.HasMember("node_limit")?request["node_limit"].GetUint64():100000;
 Solver solver(13,7,false,false,500,Options{}.model_weights,-1,limit,false,3,true,false);
 std::vector<Pending> pending{{initial_state(cards,7),NO_PARENT,{0,0,0},0}};
 std::vector<History> history;history.reserve(std::min<uint64_t>(limit?limit:100000,1000000));
 std::unordered_set<Key,KeyHash> visited;visited.reserve(4096);
 std::vector<MacroCandidate> successors;successors.reserve(64);
 std::vector<Primitive> trace;
 uint64_t expanded=0;
 const char* status="unsolvable";
 auto began=std::chrono::steady_clock::now();auto cpu_began=std::clock();
 while(!pending.empty()) {
  Pending current=std::move(pending.back());pending.pop_back();
  if(!visited.insert(solver.position_key(current.state,true)).second) continue;
  size_t identity=history.size();history.push_back({current.parent,current.movement,current.draws});
  if(solver.is_won(current.state)) {
   status="solved";
   while(history[identity].parent!=NO_PARENT) {trace.push_back(history[identity].movement);for(unsigned d=0;d<history[identity].draws;++d)trace.push_back({0,0,0});identity=history[identity].parent;}
   std::reverse(trace.begin(),trace.end());break;
  }
  if(limit && expanded>=limit) {status="budget-exhausted";break;}
  ++expanded;stock_macro_successors(solver,current.state,successors);
  std::sort(successors.begin(),successors.end(),[](const MacroCandidate& a,const MacroCandidate& b){return a.score==b.score ? a.draws>b.draws : a.score<b.score;});
  for(auto& candidate:successors) {
   pending.push_back({std::move(candidate.state),identity,candidate.movement,candidate.draws});
  }
 }
 Document response;response.SetObject();auto& a=response.GetAllocator();
 if(request.HasMember("id")) response.AddMember("id",Value(request["id"],a),a);
 response.AddMember("canonical_deal",Value(request["deal"],a),a);
 response.AddMember("status",Value(status,a),a);
 response.AddMember("expanded_positions",expanded,a);
 response.AddMember("node_limit",limit,a);
 response.AddMember("elapsed_ms",1000*std::chrono::duration<double>(std::chrono::steady_clock::now()-began).count(),a);
 response.AddMember("solver_cpu_ms",1000.0*(std::clock()-cpu_began)/CLOCKS_PER_SEC,a);
 response.AddMember("rules","klondike: draw3, unlimited redeals, no foundation rollback",a);
 response.AddMember("allow_foundation_to_tableau",false,a);
 response.AddMember("move_built_group","all partial groups",a);
 response.AddMember("streamliners","none",a);
 response.AddMember("stock_search","exact draw/recycle orbit macros",a);
 Value encoded(rapidjson::kArrayType);
 for(const auto& movement:trace) {Value triple(rapidjson::kArrayType);for(auto field:movement)triple.PushBack(field,a);encoded.PushBack(triple,a);}
 response.AddMember("primitive_moves",encoded,a);
 return response;
}
int main() {
 std::string line;
 while(std::getline(std::cin,line)) {
  try {
   Document request;request.Parse(line.c_str());if(request.HasParseError()) throw std::runtime_error("invalid JSON");
   auto response=solve(request);rapidjson::StringBuffer buffer;rapidjson::Writer<rapidjson::StringBuffer> writer(buffer);response.Accept(writer);std::cout<<buffer.GetString()<<std::endl;
  } catch(const std::exception& error) {
   Document response;response.SetObject();auto& a=response.GetAllocator();response.AddMember("status","error",a);response.AddMember("error",Value(error.what(),a),a);rapidjson::StringBuffer buffer;rapidjson::Writer<rapidjson::StringBuffer> writer(buffer);response.Accept(writer);std::cout<<buffer.GetString()<<std::endl;
  }
 }
}
