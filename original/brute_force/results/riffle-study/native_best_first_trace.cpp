#define main historical_main
#include "native_solver_trace_engine.cpp"
#undef main
#include "document.h"
#include "stringbuffer.h"
#include "writer.h"
#include <limits>
#include <stdexcept>
#include <ctime>
#include <queue>
using rapidjson::Document;
using rapidjson::Value;
using Primitive=std::array<unsigned,3>;
constexpr size_t NO_PARENT=std::numeric_limits<size_t>::max();
struct Pending {State state;size_t parent;Primitive movement;int progress;int tie;unsigned depth;uint64_t sequence;};
struct PendingLess {bool operator()(const Pending& a,const Pending& b) const {
 if(a.progress!=b.progress)return a.progress<b.progress;
 if(a.tie!=b.tie)return a.tie<b.tie;
 if(a.depth!=b.depth)return a.depth>b.depth;
 return a.sequence>b.sequence;
}};
static int progress_score(Solver& solver,const State& state) {
 int hidden=0;
 for(int p=0;p<solver.tableau_count_;++p)hidden+=solver.hidden_cards(state.tableau[p]);
 return 10*(21-hidden)+4*std::accumulate(state.foundations.begin(),state.foundations.end(),0);
}
struct History {size_t parent;Primitive movement;};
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
 std::priority_queue<Pending,std::vector<Pending>,PendingLess> pending;
 State initial=initial_state(cards,7);
 pending.push({initial,NO_PARENT,{0,0,0},progress_score(solver,initial),0,0,0});
 uint64_t sequence=1;
 std::vector<History> history;history.reserve(std::min<uint64_t>(limit?limit:100000,1000000));
 std::unordered_set<Key,KeyHash> visited;visited.reserve(4096);
 visited.insert(solver.position_key(initial,true));
 std::vector<Candidate> successors;successors.reserve(32);
 std::vector<Primitive> trace;
 uint64_t expanded=0;
 const char* status="unsolvable";
 auto began=std::chrono::steady_clock::now();auto cpu_began=std::clock();
 while(!pending.empty()) {
  Pending current=pending.top();pending.pop();
  size_t identity=history.size();history.push_back({current.parent,current.movement});
  if(solver.is_won(current.state)) {
   status="solved";
   while(history[identity].parent!=NO_PARENT) {trace.push_back(history[identity].movement);identity=history[identity].parent;}
   std::reverse(trace.begin(),trace.end());break;
  }
  if(limit && expanded>=limit) {status="budget-exhausted";break;}
  ++expanded;successors.clear();solver.generate_successors(current.state,successors,true);
  std::sort(successors.begin(),successors.end(),[](const Candidate& a,const Candidate& b){return a.score<b.score;});
  for(auto& candidate:successors) {
   Primitive movement=primitive(current.state,candidate.state);
   if(!visited.insert(solver.position_key(candidate.state,true)).second)continue;
   int progress=progress_score(solver,candidate.state);
   pending.push({std::move(candidate.state),identity,movement,progress,candidate.score,current.depth+1,sequence++});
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
 response.AddMember("search_order","best-first: 10*revealed + 4*foundations",a);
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
