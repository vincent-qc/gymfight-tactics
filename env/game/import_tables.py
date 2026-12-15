from env.lib.paths import ASSETS
"""Extract factual reward/roster tables from the pinned public HTML, without site scripts."""
from html.parser import HTMLParser
from pathlib import Path
import json,re

class Node:
    def __init__(self,tag='',attrs=()):self.tag=tag;self.attrs=dict(attrs);self.children=[]
    def text(self):return ' '.join(x.text()if isinstance(x,Node)else x for x in self.children)
    def walk(self):
        yield self
        for child in self.children:
            if isinstance(child,Node):yield from child.walk()
    def has_class(self,value):return value in self.attrs.get('class','').split()

class Parser(HTMLParser):
    def __init__(self):super().__init__();self.root=Node();self.stack=[self.root]
    def handle_starttag(self,tag,attrs):
        node=Node(tag,attrs);self.stack[-1].children.append(node)
        if tag not in('area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'):self.stack.append(node)
    def handle_endtag(self,tag):
        for i in range(len(self.stack)-1,0,-1):
            if self.stack[i].tag==tag:self.stack=self.stack[:i];break
    def handle_data(self,data):self.stack[-1].children.append(data)

def parse(folder=None):
    folder=Path(folder)if folder else Path(__file__).resolve().parent/'sources';out={}
    for slug in('hyperpop-rewards','true-damage-cashouts'):
        parser=Parser();parser.feed((folder/(slug+'.html')).read_text());rows=[]
        for node in parser.root.walk():
            if node.tag!='li':continue
            head=next((x for x in node.children if isinstance(x,Node)and x.has_class('_c6')),None)
            if not head:continue
            text=re.sub(r'\s+',' ',head.text()).strip();match=re.search(r'(?:Level|Tier) (\d+) ([\d,]+) (Hype|Bling)',text)
            if not match:continue
            body=next((x for x in node.children if isinstance(x,Node)and x.has_class('_ca')),None)
            if not body:continue
            alternatives=[x for x in body.children if isinstance(x,Node)and x.has_class('_8u')]
            if not alternatives:alternatives=[body]
            rewards=[]
            for alternative in alternatives:
                chance=next((x for x in alternative.children if isinstance(x,Node)and x.has_class('_9d')),None)
                tokens=[]
                for child in alternative.walk():
                    if child.has_class('_5t'):tokens.append(re.sub(r'\s+',' ',child.text()).strip().lstrip('+').strip())
                rewards.append({'weight':float(chance.text().strip('% '))if chance else 100,'tokens':tokens})
            rows.append({'level':int(match.group(1)),'threshold':int(match.group(2).replace(',','')),'rewards':rewards})
        out[slug]=sorted(rows,key=lambda x:x['threshold'])
    parser=Parser();parser.feed((folder/'collab-variations.html').read_text());groups=[]
    for node in parser.root.walk():
        if node.tag!='h2':continue
        names=[re.sub(r'\s+',' ',x).strip()for x in node.text().split(',')]
        if 5<=len(names)<=6 and all(len(x)<30 for x in names):groups.append(names)
    out['collab_rosters']=groups;return out

if __name__=='__main__':
    output=ASSETS / 'game/loot_tables.data.json';data=parse();output.write_text(json.dumps(data,indent=2)+'\n')
    print({k:len(v)for k,v in data.items()})
