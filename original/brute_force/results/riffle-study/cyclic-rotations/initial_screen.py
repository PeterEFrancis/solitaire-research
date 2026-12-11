from pathlib import Path
import hashlib,json,subprocess,time,csv
from collections import Counter
from brute_force.riffle_study import new_deck,physical_deal,RULES
from brute_force.matched_klondike import verify_win
from brute_force.deadlock_closure import DeadlockClosure
from brute_force.stock_aware_closure import StockAwareClosure
binary=Path('/tmp/solitaire-riffle/build/lonelybot_raw_2level_safe_tableau')
sha=hashlib.sha256(binary.read_bytes()).hexdigest()
assert sha=='1e8b0c297bc82bd93186ab9610dc06d9eb307c9176c4873b6869455e097e2809'
out=Path('original/brute_force/results/riffle-study/cyclic-rotations');out.mkdir(exist_ok=True)
deck=new_deck();cases={k:{'offset':k,'deck':list(deck[k:]+deck[:k]),'deal':list(physical_deal(deck[k:]+deck[:k]))} for k in range(52)}
def name(c):return ('A','2','3','4','5','6','7','8','9','10','J','Q','K')[c%13]+'♣♦♠♥'[c//13]
for row in cases.values():row['top_card']=name(row['deck'][0])
input_path=out/'input.jsonl'
input_path.write_text(''.join(json.dumps({'id':k,'deal':row['deal']},separators=(',',':'))+'\n' for k,row in cases.items()))
command=[str(binary),'--input',str(input_path.resolve()),'--workers','6','--max-visits','1000000','--time-limit-ms','1000']
p=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,bufsize=1)
with (out/'outcomes.jsonl').open('w',buffering=1) as f:
 for line in p.stdout:
  raw=json.loads(line);k=raw['id'];row=cases[k];assert raw['canonical_deal']==row['deal']
  row.update(verdict='unknown',raw=raw,binary_sha256=sha)
  assert raw['abstract_move_dominance'] is False and raw['search_pruner']=='NoPruner' and raw['search_allows_foundation_rollback'] is False
  if raw['verdict']=='win':
   assert not any(1<=m[0]<=4 for m in raw['primitive_moves'])
   row['certificate']=verify_win(row['deal'],raw['primitive_moves']);row['verdict']='win'
  elif raw['exhausted_abstract_graph'] is True:row['verdict']='loss'
  f.write(json.dumps(row,separators=(',',':'))+'\n')
code=p.wait();errors=p.stderr.read();assert code==0,(code,errors)
assert all('verdict' in r for r in cases.values())
summary={'rules':RULES,'starting_deck':list(deck),'rotation_definition':'offset k moves original top k cards to bottom; no riffles; standard row-by-row deal','binary_sha256':sha,'counts':dict(Counter(r['verdict'] for r in cases.values())),'rows':[{'offset':k,'top_card':r['top_card'],'verdict':r['verdict'],'visits':r['raw']['visited_states']} for k,r in cases.items()]}
(out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
with (out/'data.csv').open('w') as f:
 w=csv.DictWriter(f,fieldnames=['offset','top_card','verdict','visits']);w.writeheader();w.writerows(summary['rows'])
print(json.dumps(summary,ensure_ascii=False,indent=2),flush=True)
