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

int check(Solver& solver, const State& initial, bool macro, uint64_t budget) {
    std::vector<State> pending{initial};
    std::unordered_set<Key, KeyHash> seen;
    std::vector<Candidate> successors;
    while (!pending.empty()) {
        State current = pending.back(); pending.pop_back();
        if (!seen.insert(solver.position_key(current, true)).second) continue;
        if (solver.is_won(current)) return 1;
        if (seen.size() >= budget) return -1;
        successors.clear();
        if (macro) {
            std::vector<MacroCandidate> macro_successors;
            stock_macro_successors(solver,current,macro_successors);
            for (auto& candidate:macro_successors) successors.push_back({candidate.score,0.0,std::move(candidate.state)});
        } else solver.generate_successors(current,successors,false);
        std::sort(successors.begin(), successors.end(), [](const Candidate&a,const Candidate&b){return a.score<b.score;});
        for (auto& candidate:successors) pending.push_back(std::move(candidate.state));
    }
    return 0;
}

int main(int argc,char**argv) {
    int n=argc>1?std::stoi(argv[1]):3, t=argc>2?std::stoi(argv[2]):3, samples=argc>3?std::stoi(argv[3]):1000;
    uint64_t budget=500000;
    Solver solver(n,t,false,false,500,Options{}.model_weights,-1,0,false,3,true,false);
    std::mt19937_64 rng(2026121031);
    std::vector<int> deck(4*n); std::iota(deck.begin(),deck.end(),0);
    int checked=0,unknown=0;
    if (n==2 && t==0) {
        State tail{};tail.foundations[2]=2;tail.foundations[3]=2;
        tail.stock[0]=3;tail.stock[1]=2;tail.stock[2]=0;tail.stock_size=3;
        tail.waste[0]=make_face_up(1);tail.waste_size=1;
        std::vector<MacroCandidate> candidates;
        stock_macro_successors(solver,tail,candidates);
        bool found=false;
        for(const auto& candidate:candidates) if(candidate.draws==3 && candidate.state.foundations[1]==1)found=true;
        if(!found){std::cerr<<"TAIL_ORBIT_MISSING\n";return 3;}
        std::cout<<"tail_orbit_ok\n";
    }
    for(int trial=0;trial<samples;++trial) {
        std::shuffle(deck.begin(),deck.end(),rng);
        State state{}; int cursor=0;
        for(int column=0;column<t;++column){
            for(int row=0;row<=column;++row)state.tableau[column].cards[state.tableau[column].size++]=deck[cursor++];
            state.tableau[column].cards[state.tableau[column].size-1]|=kFaceUp;
        }
        for(int i=4*n-1;i>=cursor;--i)state.stock[state.stock_size++]=deck[i];
        int force=check(solver,state,true,budget);
        int full=check(solver,state,false,budget);
        if(force<0 || full<0){++unknown;continue;}
        ++checked;
        if(force!=full){std::cout<<"COUNTEREXAMPLE n="<<n<<" t="<<t<<" trial="<<trial<<" deck=";for(int c:deck)std::cout<<c<<",";std::cout<<"\n";return 2;}
        if((trial+1)%1000==0)std::cerr<<"trial="<<trial+1<<" checked_all="<<checked<<" unknown="<<unknown<<"\n";
    }
    std::cout<<"done samples="<<samples<<" checked_all="<<checked<<" unknown="<<unknown<<"\n";
}
