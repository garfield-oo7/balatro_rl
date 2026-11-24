import gzip,json,glob,collections,csv
rows=list(csv.DictReader(open('/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/lists/sample.tsv'),delimiter='\t'))
want=collections.defaultdict(set)
for r in rows: want[r['archive_file']].add(int(r['deal']))
root='/home/lostcase/personal_projects/balatro_rl/archive/round29/out/'
full=collections.Counter(); tot=collections.Counter(); neg=collections.Counter()
rrfree=0; games=0
for f,deals in want.items():
    for line in gzip.open(root+f):
        g=json.loads(line)
        if g['row']['seed'] not in deals: continue
        games+=1; rrfree+=g['row'].get('rr_out_free_slot',0)
        for b in g['blinds']:
            a=b['ante']
            if a<4: continue
            board=json.loads(b['entry_board'])
            nneg=sum(1 for j in board if 'negative' in str(j.get('edition','')))
            slots=5+nneg
            tot[a]+=1; full[a]+= len(board)>=slots; neg[a]+=nneg>0
print('games',games,'rr_out_free_slot',rrfree)
for a in sorted(tot): print(a, tot[a], 'full %.3f'%(full[a]/tot[a]), 'neg %.3f'%(neg[a]/tot[a]))
