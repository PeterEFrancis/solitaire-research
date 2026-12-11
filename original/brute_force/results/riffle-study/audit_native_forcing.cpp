#define main native_solver_original_main
#include "/tmp/solitaire-riffle/adapter/native_solver_trace_engine.cpp"
#undef main

int check(Solver& solver, const State& initial, bool forcing, uint64_t budget) {
    std::vector<State> pending{initial};
    std::unordered_set<Key, KeyHash> seen;
    std::vector<Candidate> successors;
    while (!pending.empty()) {
        State current = pending.back(); pending.pop_back();
        if (!seen.insert(solver.position_key(current, true)).second) continue;
        if (solver.is_won(current)) return 1;
        if (seen.size() >= budget) return -1;
        successors.clear(); solver.generate_successors(current, successors, forcing);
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
    for(int trial=0;trial<samples;++trial) {
        std::shuffle(deck.begin(),deck.end(),rng);
        State state{}; int cursor=0;
        for(int column=0;column<t;++column){
            for(int row=0;row<=column;++row)state.tableau[column].cards[state.tableau[column].size++]=deck[cursor++];
            state.tableau[column].cards[state.tableau[column].size-1]|=kFaceUp;
        }
        for(int i=4*n-1;i>=cursor;--i)state.stock[state.stock_size++]=deck[i];
        int force=check(solver,state,true,budget);
        if(force!=0){if(force<0)++unknown;continue;}
        int full=check(solver,state,false,budget);
        if(full<0){++unknown;continue;}
        ++checked;
        if(full==1){std::cout<<"COUNTEREXAMPLE n="<<n<<" t="<<t<<" trial="<<trial<<" deck=";for(int c:deck)std::cout<<c<<",";std::cout<<"\n";return 2;}
        if((trial+1)%1000==0)std::cerr<<"trial="<<trial+1<<" checked_losses="<<checked<<" unknown="<<unknown<<"\n";
    }
    std::cout<<"done samples="<<samples<<" checked_losses="<<checked<<" unknown="<<unknown<<"\n";
}
