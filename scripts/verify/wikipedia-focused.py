"""Verify the collected selection, indexed archive and installation manifest."""
from pathlib import Path
import sys, json, hashlib
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'build/tools/python'))
from libzim.reader import Archive
from libzim.search import Query, Searcher

summary_path=ROOT/'content/metadata/wikipedia-focused-summary.json'
summary=json.loads(summary_path.read_text(encoding='utf-8'))
selection=json.loads((ROOT/'content/metadata/wikipedia-selection.json').read_text(encoding='utf-8'))
articles=selection['articles']
assert not selection['missing']
assert len(articles)==summary['article_count']
assert len({a['path'] for a in articles})==len(articles)
assert set(summary['topics'])=={f'{p}{i:02}' for p,n in [('N',30),('Q',22)] for i in range(1,n+1)}
assert all(n>0 for n in summary['topics'].values())
zim_path=ROOT/summary['zim_path']
assert zim_path.stat().st_size==summary['zim_bytes']<summary['budget_bytes']
assert hashlib.sha256(zim_path.read_bytes()).hexdigest()==summary['zim_sha256']
archive=Archive(str(zim_path))
assert archive.check() and archive.has_fulltext_index
paths={a['offline_path'] for a in articles}
actual={e.path for e in archive.iter_by_path() if e.path.startswith('articles/')}
assert paths==actual, (paths-actual,actual-paths)
for a in articles:
    content=bytes(archive.get_entry_by_path(a['offline_path']).get_item().content)
    assert hashlib.sha256(content).hexdigest()==a['offline_sha256'],a['title']
    assert (ROOT/summary['portable_html_path']/a['offline_path']).read_bytes()==content
    assert archive.get_entry_by_title(a['title']).path==a['offline_path']
results={}
searcher=Searcher(archive)
for text in ['water purification','soil fertility','battery','sepsis']:
    search=searcher.search(Query().set_query(text))
    found=list(search.get_results(0,10))
    assert found,text
    assert any(item.path in paths for item in found),text
    results[text]=search.get_estimated_matches()
summary['search_queries_verified']=results
summary_path.write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
print(json.dumps({'articles_verified':len(articles),'topics_verified':len(summary['topics']),'fulltext_search':results,'zim_bytes':summary['zim_bytes'],'portable_html_bytes':summary['portable_html_bytes']},indent=2))
