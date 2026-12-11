"""Read-only fixed-cohort proof audit, with append-only incremental replay cache."""
from __future__ import annotations
import argparse,hashlib,json,mmap,os,sys,time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime,timezone
from multiprocessing import get_context
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'original'))
from brute_force.riffle_study import sample_deck,physical_deal,RULES
from brute_force.solvitaire_adapter import verify_trace
from brute_force.matched_klondike import verify_win
from brute_force.deadlock_closure import DeadlockClosure,ClosureResult
from brute_force.stock_aware_closure import StockAwareClosure,StockClosureCertificate
from solitaire.game import DeckConfig

RAW_LOSSES={'e287447e158facc730ad084b3340151a607318e28510094a77d86ad14707b750','05b995a4f3651f270ae3a58b5393237300704c4bd8f627763b7e3fe520561ec5','1e8b0c297bc82bd93186ab9610dc06d9eb307c9176c4873b6869455e097e2809'}
STOCK_SHA='a01f41c461710d2c36f78a547351a585089ca3eafdb495564a79cecbdfe6f97f'
NATIVE_LOSSES={'4b82782a292346b6f66f29e4b3e0e55e4d9d5655a07a967dbeac220502d3d58d','1d2364e4972c31a33fe0d453c9b50b73c0403961e7caaa9cc5005bd6e4ed1a4a','b3d0f6e8d64cf92226684f9b10d003db5af98dd3bdf7357329f65e68af89961b'}
SV_LOSS='dab40e887cff4e4e5a346ca0c36ff99c25d47859a0eaad118a01f0701887daea'
SHA=lambda blob:hashlib.sha256(blob).hexdigest()
def file_sha(path):return SHA(Path(path).read_bytes())
def hash_prefix(path,length):
 h=hashlib.sha256()
 with path.open('rb') as stream:
  left=length
  while left:
   chunk=stream.read(min(left,8<<20))
   if not chunk:raise RuntimeError('source truncated')
   h.update(chunk);left-=len(chunk)
 return h.hexdigest()
def complete_boundary(path,size):
 if not size:return 0
 with path.open('rb') as stream:
  stream.seek(size-1)
  if stream.read(1)==b'\n':return size
  end=size
  while end:
   start=max(0,end-65536);stream.seek(start);block=stream.read(end-start)
   at=block.rfind(b'\n')
   if at>=0:return start+at+1
   end=start
 return 0

def approved_additions_artifacts(protocol):
 docpath=Path('/tmp/solitaire-riffle/raw-2level-tableau-oracle-audit.json');doc=json.loads(docpath.read_text())
 expected='1e8b0c297bc82bd93186ab9610dc06d9eb307c9176c4873b6869455e097e2809'
 if doc['binary']['sha256']!=expected or file_sha(doc['binary']['path'])!=expected:raise RuntimeError('approved two-level binary hash mismatch')
 if file_sha(doc['changed_source']['path'])!=doc['changed_source']['sha256']:raise RuntimeError('two-level source changed since approval')
 if file_sha(doc['baseline_audit']['path'])!=doc['baseline_audit']['sha256']:raise RuntimeError('two-level baseline proof changed')
 stock_source=Path.cwd()/'original/brute_force/stock_aware_closure.py'
 if file_sha(stock_source)!=STOCK_SHA:raise RuntimeError('stock-aware verifier source changed since approval')
 stock_doc_path=Path('/tmp/solitaire-riffle/stock-aware-initial-oracle-proof.json');stock_doc=json.loads(stock_doc_path.read_text())
 screen_path=Path(stock_doc['hardtail_screen']['path']);screen=json.loads(screen_path.read_text())
 if file_sha(screen_path)!=stock_doc['hardtail_screen']['sha256'] or screen['source_sha256']!=STOCK_SHA:raise RuntimeError('stock-aware approval artifact mismatch')
 oracle=StockAwareClosure()
 for item in screen['certificates']:
  n,i=item['id'];deal=physical_deal(sample_deck(n,i,protocol['independent_sample_seed'],protocol['new_deck_order']))
  if not oracle.verify_certificate(deal,StockClosureCertificate(**item['certificate'])):raise RuntimeError(('invalid stock-aware approval example',n,i))
 return {'two_level_proof':{'path':str(docpath),'sha256':file_sha(docpath),'binary_sha256':expected},'stock_aware_proof':{'path':str(stock_doc_path),'sha256':file_sha(stock_doc_path),'verifier_source_sha256':STOCK_SHA,'approval_examples_checked':len(screen['certificates'])}}

def inputs_for_phases(root):
 bindings={};files=[]
 phases=[json.loads(line) for line in (root/'phases.jsonl').read_text().splitlines() if line]
 seen=set()
 for phase in phases:
  if 'max_visits' not in phase:continue
  binary=phase['binary_sha256'];perm=''.join(map(str,phase.get('suit_permutation',(0,1,2,3))))
  name=f"candidate-{binary[:8]}-{perm}-{phase['max_visits']}-{phase['time_limit_ms']}.input.jsonl"
  explicit=phase.get('input_path')
  path=Path(explicit) if explicit else root/name
  if not path.exists() and not explicit:path=root/f"candidate-{phase['max_visits']}-{phase['time_limit_ms']}.input.jsonl"
  if not path.exists():raise RuntimeError(('missing candidate input binding',name))
  binding=(binary,perm,str(path))
  if binding in seen:continue
  seen.add(binding);h=hashlib.sha256();count=0
  with path.open('rb') as stream:
   for line in stream:
    h.update(line);job=json.loads(line);n,i=job['id'];deal=job['deal']
    if len(deal)!=52 or set(deal)!=set(range(52)):raise RuntimeError('invalid candidate input permutation')
    key=(binary,perm,n,i);value=SHA(bytes(deal))
    if key in bindings and bindings[key]!=value:raise RuntimeError(('inconsistent candidate input',key))
    bindings[key]=value;count+=1
  if phase.get('input_sha256') and phase['input_sha256']!=h.hexdigest():raise RuntimeError(('explicit phase input hash mismatch',str(path)))
  files.append({'path':str(path),'sha256':h.hexdigest(),'jobs':count,'binary_sha256':binary,'suit_permutation':perm})
 return bindings,files

M=None;P=None;BIND=None;CLOSURE=None;STOCK=None;ALLOWED_RAW=None

def init_worker(source,boundary,protocol,bindings,allowed):
 global M,P,BIND,CLOSURE,STOCK,ALLOWED_RAW
 stream=open(source,'rb');M=mmap.mmap(stream.fileno(),boundary,access=mmap.ACCESS_READ)
 P=protocol;BIND=bindings;CLOSURE=DeadlockClosure(DeckConfig(draw_count=3,max_recycles=None));STOCK=StockAwareClosure();ALLOWED_RAW=allowed

def verify_one(meta):
 n,i,offset,length,row_sha,verdict,*_=meta
 try:
  blob=M[offset:offset+length]
  if SHA(blob)!=row_sha:raise RuntimeError('record changed during snapshot replay')
  row=json.loads(blob)
  if (row['shuffles'],row['index'],row['verdict'])!=(n,i,verdict):raise RuntimeError('metadata mismatch')
  deck=sample_deck(n,i,P['independent_sample_seed'],P['new_deck_order']);deal=physical_deal(deck)
  if list(deck)!=row['deck'] or list(deal)!=row['deal']:raise RuntimeError('seed/deck/deal mismatch')
  raw=row.get('raw',{});method=row.get('method');binary=row.get('phase_binary_sha256')
  if raw and raw.get('id')!=[n,i]:raise RuntimeError('raw identity mismatch')
  perm=raw.get('suit_permutation',[0,1,2,3])
  if sorted(perm)!=list(range(4)) or len({perm[x]%2 for x in (0,2)})!=1:raise RuntimeError('invalid color-preserving suit map')
  transformed=[13*perm[c//13]+c%13 for c in deal]
  if 'canonical_deal' in raw and raw['canonical_deal']!=transformed:raise RuntimeError('raw canonical input/suit map mismatch')
  if method in ('independently-replayed-candidate-witness','constructive-candidate-search','complete-raw-abstract-search'):
   key=(binary,''.join(map(str,perm)),n,i)
   if BIND.get(key)!=SHA(bytes(transformed)):raise RuntimeError(('candidate input binding missing/mismatched',key))
  kind='identity-only';proof=SHA(bytes(deal));loss_hash=None
  if verdict=='win':
   if 'primitive_moves' in raw:
    moves=raw['primitive_moves']
    if any(1<=move[0]<=4 for move in moves):raise RuntimeError('foundation rollback in accepted primitive witness')
    certificate=verify_win(deal,moves);proof=certificate['primitive_trace_sha256'];kind='physical-primitive-win'
    saved=row.get('certificate',{})
    if saved.get('primitive_trace_sha256')!=proof or saved.get('moves')!=certificate['moves'] or saved.get('independently_verified') is not True:raise RuntimeError('persisted primitive checker certificate mismatch')
   else:
    if raw.get('status')!='solved':raise RuntimeError('winning row lacks solved trace')
    if any(move['from']<4 for move in raw['moves']):raise RuntimeError('foundation rollback in accepted SV witness')
    certificate=verify_trace(deal,raw);kind='physical-SV-macro-win'
    if row.get('certificate')!=certificate:raise RuntimeError('persisted SV checker certificate mismatch')
    proof=SHA(json.dumps(certificate,sort_keys=True,separators=(',',':')).encode())
  elif verdict=='loss':
   if method=='verified-deadlock-certificate':
    saved=row['certificate'];hidden=tuple(saved['hidden_cards'])
    proposal=ClosureResult(CLOSURE.full_mask^sum(1<<c for c in hidden),hidden,tuple(saved['frontier_cards']),saved['space_possible'])
    if not CLOSURE.verify_certificate(deal,proposal):raise RuntimeError('stored closed hidden-set invariant is invalid')
    kind='independent-deadlock-invariant';proof=SHA(json.dumps(saved,sort_keys=True,separators=(',',':')).encode())
   elif method=='verified-stock-aware-closure-certificate':
    saved=row['certificate']
    if not STOCK.verify_certificate(deal,StockClosureCertificate(**saved)):raise RuntimeError('stored stock-aware initial-deal invariant is invalid')
    kind='independent-stock-aware-invariant';proof=SHA(json.dumps(saved,sort_keys=True,separators=(',',':')).encode())
   elif method=='complete-raw-abstract-search':
    if binary not in ALLOWED_RAW:raise RuntimeError(('unapproved raw loss hash; root approval required',binary))
    if (raw.get('exhausted_abstract_graph') is not True or raw.get('abstract_move_dominance') is not False or raw.get('search_pruner')!='NoPruner' or raw.get('search_allows_foundation_rollback') is not False or raw.get('allow_foundation_to_tableau') is not False):raise RuntimeError('raw loss not an approved exhausted graph configuration')
    if raw.get('reason')!='raw_abstract_graph_exhausted_unproved':raise RuntimeError('raw exhaustion reason mismatch')
    if raw.get('canonical_deal')!=transformed:raise RuntimeError('raw loss input echo absent/wrong')
    if binary=='05b995a4f3651f270ae3a58b5393237300704c4bd8f627763b7e3fe520561ec5' and raw.get('tableau_safety')!='both opposite foundations at least rank_index':raise RuntimeError('safe tableau configuration mismatch')
    if binary=='1e8b0c297bc82bd93186ab9610dc06d9eb307c9176c4873b6869455e097e2809' and raw.get('tableau_safety')!='two-level: opposite >= rank-2; other same-color >= rank-3 (rank one-based)':raise RuntimeError('two-level tableau configuration mismatch')
    kind='approved-complete-raw-loss';loss_hash=binary
   elif method in ('complete-solvitaire-search','complete-native-search'):
    if (raw.get('status')!='unsolvable' or raw.get('rules')!=RULES or raw.get('allow_foundation_to_tableau') is not False or raw.get('move_built_group')!='all partial groups' or raw.get('streamliners')!='none' or raw.get('canonical_deal')!=list(deal)):raise RuntimeError('physical exact loss rules/status/input mismatch')
    if method=='complete-solvitaire-search':
     if (binary or P['binary_sha256'])!=SV_LOSS:raise RuntimeError('unapproved Solvitaire loss binary')
     loss_hash=SV_LOSS
    else:
     if binary not in NATIVE_LOSSES:raise RuntimeError('unapproved native complete-loss binary')
     loss_hash=binary
    kind='approved-complete-physical-loss'
   else:raise RuntimeError(('unrecognized loss method',method))
  elif verdict!='unknown':raise RuntimeError('invalid outcome label')
  return [n,i,offset,length,row_sha,verdict,kind,proof,loss_hash]
 except BaseException as error:
  raise RuntimeError(f'{n}:{i}: {type(error).__name__}: {error}') from error

def run(args):
 started=time.perf_counter();root=args.root.resolve();source=root/'outcomes.jsonl';protocol=json.loads((root/'protocol.json').read_text())
 approved_artifacts=approved_additions_artifacts(protocol)
 stat=source.stat();boundary=complete_boundary(source,stat.st_size)
 old=None;latest={};start_offset=0;prefix=hashlib.sha256();line_count=0
 if args.incremental:
  old=json.loads(args.incremental.read_text());start_offset=old['snapshot_byte_offset']
  if old['protocol_sha256']!=file_sha(root/'protocol.json'):raise RuntimeError('base protocol changed since audit')
  if boundary<start_offset or (stat.st_dev,stat.st_ino)!=tuple(old['source_device_inode']):raise RuntimeError('source replaced/truncated since audit')
  if hash_prefix(source,start_offset)!=old['snapshot_prefix_sha256']:raise RuntimeError('previously audited prefix changed')
  latest={(m[0],m[1]):m for m in old['verified_latest']};line_count=old['snapshot_record_count']
  # Continue the SHA state by reading the immutable old prefix; no proofs replayed.
  with source.open('rb') as stream:
   left=start_offset
   while left:
    chunk=stream.read(min(left,8<<20));prefix.update(chunk);left-=len(chunk)
 with source.open('rb') as stream:
  stream.seek(start_offset)
  while stream.tell()<boundary:
   offset=stream.tell();line=stream.readline();end=stream.tell()
   if end>boundary or not line.endswith(b'\n'):raise RuntimeError('snapshot ended inside JSONL record')
   prefix.update(line);line_count+=1;r=json.loads(line);n,i=r['shuffles'],r['index'];verdict=r['verdict']
   if type(n) is not int or type(i) is not int or not 0<=n<=10 or not 0<=i<(1 if n==0 else 10000):raise RuntimeError(('out-of-cohort ID',n,i))
   if verdict not in ('win','loss','unknown'):raise RuntimeError('invalid verdict')
   key=(n,i);previous=latest.get(key)
   if previous and previous[5] in ('win','loss') and verdict in ('win','loss') and previous[5]!=verdict:raise RuntimeError(('contradictory definitive verdicts',key,previous[5],verdict))
   if previous and previous[5] in ('win','loss') and verdict=='unknown':raise RuntimeError(('definitive result downgraded',key))
   latest[key]=[n,i,offset,len(line),SHA(line),verdict]
 if len(latest)!=100001 or set(latest)!={(0,0)}|{(n,i) for n in range(1,11) for i in range(10000)}:raise RuntimeError('frozen cohort missing or duplicated IDs')
 bindings,input_files=inputs_for_phases(root)
 approved=RAW_LOSSES|set(args.approve_raw_hash)
 changed=[m for m in latest.values() if len(m)==6]
 print(json.dumps({'event':'indexed','snapshot_byte_offset':boundary,'records':line_count,'unique_deals':len(latest),'replay_jobs':len(changed),'cached_replays':len(latest)-len(changed)}),flush=True)
 with ProcessPoolExecutor(max_workers=args.workers,mp_context=get_context('fork'),initializer=init_worker,initargs=(str(source),boundary,protocol,bindings,approved)) as pool:
  for count,result in enumerate(pool.map(verify_one,changed,chunksize=40),1):
   latest[result[0],result[1]]=result
   if count%5000==0:print(json.dumps({'event':'verified','jobs':count,'of':len(changed)}),flush=True)
 if hash_prefix(source,boundary)!=prefix.hexdigest():raise RuntimeError('snapshot prefix changed during verification')
 rows=[latest[k] for k in sorted(latest)]
 report={'status':'passed','completed_utc':datetime.now(timezone.utc).isoformat(),'elapsed_seconds':time.perf_counter()-started,'source':str(source),'source_device_inode':[stat.st_dev,stat.st_ino],'source_size_at_start':stat.st_size,'snapshot_byte_offset':boundary,'snapshot_record_count':line_count,'snapshot_prefix_sha256':prefix.hexdigest(),'partial_tail_bytes_at_start':stat.st_size-boundary,'protocol_sha256':file_sha(root/'protocol.json'),'unique_fixed_sample_ids':len(rows),'regenerated_all_fixed_decks_and_physical_deals':True,'all_latest_wins_replayed_without_rollback':True,'all_latest_losses_checked_against_approved_rules_and_sources':True,'contradictory_definitive_outcomes':0,'counts':dict(Counter(m[5] for m in rows)),'proof_kinds':dict(Counter(m[6] for m in rows)),'loss_binary_hash_counts':dict(Counter(m[8] for m in rows if m[8])),'raw_loss_hashes_approved_for_this_audit':sorted(approved),'input_bindings':input_files,'replayed_this_run':len(changed),'cached_proofs_reused':len(rows)-len(changed),'audit_source_sha256':file_sha(__file__),'checker_source_sha256':{name:file_sha(Path.cwd()/'original/brute_force'/name) for name in ('riffle_study.py','matched_klondike.py','solvitaire_adapter.py','deadlock_closure.py')},'verified_latest_columns':['shuffles','index','byte_offset','byte_length','row_sha256','verdict','proof_kind','proof_digest','loss_binary_sha256'],'verified_latest':rows}
 report['additional_approved_artifacts']=approved_artifacts
 report['checker_source_sha256']['stock_aware_closure.py']=STOCK_SHA
 target=args.report.resolve();temporary=target.with_suffix('.tmp');temporary.write_text(json.dumps(report,separators=(',',':'))+'\n');temporary.replace(target)
 print(json.dumps({k:v for k,v in report.items() if k not in ('verified_latest','input_bindings')}),flush=True)

if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--root',type=Path,default=Path('original/brute_force/results/riffle-study'));parser.add_argument('--report',type=Path,default=Path('/tmp/solitaire-riffle/main-independent-audit.json'));parser.add_argument('--incremental',type=Path);parser.add_argument('--workers',type=int,default=2);parser.add_argument('--approve-raw-hash',action='append',default=[]);args=parser.parse_args()
 if not 1<=args.workers<=2:parser.error('at most two replay workers allowed')
 run(args)
