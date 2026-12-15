"""Local-only bridge DDS service; requires endplay. Serves index.html and /api/dds."""
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import json, webbrowser, threading, re
SEATS='NESW'; SUITS='SHDC'; RANKS='23456789TJQKA'
try:
    from endplay import _dds
except Exception as e:
    raise SystemExit('DDS dependency unavailable. Run: py -3.12 -m pip install endplay==0.5.12\n'+str(e))
ROOT=Path(__file__).resolve().parent

def solve(pos):
    hands=pos['hands']; trick=pos['trick']; turn=pos['turn']; contract=pos['contract']
    if turn not in SEATS or len(turn)!=1 or not re.fullmatch(r'[1-7](NT|[SHDC])',contract) or len(trick)>3: raise ValueError('invalid position')
    leader=(SEATS.index(turn)-len(trick))%4
    cards=[c for p in SEATS for c in hands[p]]+[x['c'] for x in trick]
    if any(not re.fullmatch(r'[SHDC][23456789TJQKA]',c) for c in cards) or len(set(cards))!=len(cards) or len(cards)%4 or not 4<=len(cards)<=52: raise ValueError('invalid cards')
    if any(x['p']!=SEATS[(leader+i)%4] for i,x in enumerate(trick)): raise ValueError('invalid trick order')
    if any(len(hands[p])+sum(x['p']==p for x in trick)!=len(cards)//4 for p in SEATS): raise ValueError('invalid hand lengths')
    dl=_dds.deal(); dl.trump=4 if contract[1:]=='NT' else SUITS.index(contract[1]); dl.first=leader
    for i,x in enumerate(trick):
        dl.currentTrickSuit[i]=SUITS.index(x['c'][0]); dl.currentTrickRank[i]=RANKS.index(x['c'][1])+2
    for i,p in enumerate(SEATS):
        for c in hands[p]: dl.remainCards[i][SUITS.index(c[0])] |= 1<<(RANKS.index(c[1])+2)
    legal=[c for c in hands[turn] if trick and c[0]==trick[0]['c'][0]] or hands[turn]
    fut=_dds.futureTricks(); _dds.SolveBoard(dl,-1,3,1,fut,0)
    scores={}
    for i in range(fut.cards):
        r=fut.rank[i]; s=fut.suit[i]; v=fut.score[i]
        for rank in range(2,15):
            if rank==r or fut.equals[i] & (1<<rank): scores[SUITS[s]+RANKS[rank-2]]=v
    if any(c not in scores or not 0<=scores[c]<=len(cards)//4 for c in legal): raise ValueError('DDS did not return every legal card score')
    return {'exact':True,'source':'Native DDS / endplay','scores':{c:scores[c] for c in legal},'nodes':fut.nodes}

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.split('?')[0] not in ('/','/index.html'): self.send_error(404); return
        content=(ROOT/'index.html').read_bytes();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(content)));self.end_headers();self.wfile.write(content)
    def do_POST(self):
        if self.path!='/api/dds': self.send_error(404);return
        try:
            n=int(self.headers.get('Content-Length',0));
            if not 0<n<=20000: raise ValueError('invalid request size')
            data=solve(json.loads(self.rfile.read(n))); status=200
        except Exception as e: data={'exact':False,'error':str(e)};status=400
        content=json.dumps(data).encode();self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(content)));self.end_headers();self.wfile.write(content)
if __name__=='__main__':
    url='http://127.0.0.1:8765/'; print('KCBL DDS server: '+url+' (Ctrl+C to stop)');server=HTTPServer(('127.0.0.1',8765),Handler);threading.Timer(0.8,lambda:webbrowser.open(url)).start();server.serve_forever()
