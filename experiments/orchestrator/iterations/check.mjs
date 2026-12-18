// Run only on inspected source, outside agent environments. Node 22.14.
import {readFileSync} from 'node:fs';
import {stripTypeScriptTypes} from 'node:module';
import {deepStrictEqual as eq} from 'node:assert';
const [task, root] = process.argv.slice(2);
const original = new URL('../../fixture/homepage/',import.meta.url);
const locator='src/comments/paragraph-comments/paragraph-locator.ts';
const graph='src/comments/graph-utils.ts';
const gallery='src/components/gallery/tagUtils.ts';
const path = {F:gallery, G:graph,H:locator,I:locator,J:graph,K:'src/storage/appStorage.ts',L:gallery}[task];
async function load(base) {
  const raw=readFileSync(base ? `${base}/${path}` : new URL(path,original),'utf8');
  const js=stripTypeScriptTypes(raw.replace(/^import (?:type )?\{[^}]+\} from ['"]\.\/dataModel['"];?/m,'')
    .replace(/^import .* from ['"]\.\.\/constants['"];?/m,"const SourceTypes=['PSSJ','WtDR','SoWB'];"));
  return import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
}
const m=await load(root);
function check(label,fn){
  try { fn(); console.log('PASS',label); }
  catch(e){ console.log('FAIL',label,e.message.slice(0,120)); process.exitCode=1; }
}
if(task==='F') {
  const parse=q=>m.parseActiveGalleryTags(new URLSearchParams(q));
  check('occurrences',()=>eq(parse('tags=red,c:foo&sort=x&tags=blue,c:bar'),['c:bar','c:foo','blue','red']));
  check('blank',()=>eq(parse('tags=&tags=blue&tags&tags=RED'),['blue','red']));
  check('selection',()=>eq(parse('tags=A:z,S:k,!!&tags=a:a,s:j,RED&tags=red'),['a:z','s:k','red']));
  check('canonical',()=>{eq(parse('q=tags'),[]); const t=['a:x','s:y','blue'];
    eq(m.buildGalleryTagQueryValue(t),'a:x,s:y,blue'); eq(parse('tags='+m.buildGalleryTagQueryValue(t)),t);
    eq(m.toggleGalleryTagSelection(t,'a:b'),['a:b','s:y','blue']);});
} else if(task==='G') {
  const base=await load();
  const thread=edges=>Object.freeze({rootCommentId:'r',commentsById:Object.freeze(Object.fromEntries(
    Object.entries(edges).map(([id,replyIds])=>[id,Object.freeze({id,replyIds:Object.freeze(replyIds)})])))});
  const t=thread({o:['x','q'],q:['o'],r:['b','a','b','missing'],a:['x','y'],b:['z','x'],z:['y'],x:['r'],y:['y']});
  const g=m.buildThreadGraph(t),ref=base.buildThreadGraph(t);
  check('shortest',()=>{eq(m.getCommentAncestors(g,'x'),['b','r']);eq(g.depthById.get('y'),2);
    eq(m.getCommentAncestors(g,'y'),['a','r']);eq(g.parentById.get('r'),null);});
  check('ties',()=>{eq(g.treeChildIdsById.get('r'),['b','a']);eq(g.treeChildIdsById.get('b'),['z','x']);
    eq(g.treeChildIdsById.get('o'),['q']);});
  check('diagnostics',()=>{for(const k of ['issues','childIdsById','parentIdsById','commentIds'])eq(g[k],ref[k]);});
  check('disconnected and render',()=>{eq(m.getThreadRenderOrder(g),m.getThreadRenderOrder(ref));
    eq(g.orphanCommentIds,ref.orphanCommentIds);eq(g.parentById.get('o'),'q');eq(g.parentById.get('q'),'o');
    const noRoot=thread({a:['b'],b:['a']});eq(m.buildThreadGraph(noRoot),base.buildThreadGraph(noRoot));});
  check('deep',()=>{const edges={r:['n1']};for(let i=1;i<30000;i++)edges['n'+i]=i===29999?[]:['n'+(i+1)];
    const deep=m.buildThreadGraph(thread(edges));eq(deep.depthById.get('n29999'),29999);eq(deep.traversalOrder.length,30000);});
} else if(task==='H') {
  const paras=s=>Object.freeze([...s].map(content=>Object.freeze({content})));
  const test=(before,i,after,expected,index=i)=>{
    const loc=m.createParagraphLocation('b','c',paras(before),i);loc.paragraphIndex=index;
    Object.freeze(loc.tertiaryKey);Object.freeze(loc);const ps=paras(after);
    eq(m.findParagraphForJump(loc,ps)===(expected===null?null:ps[expected]),true);
  };
  check('ambiguous',()=>{test('axb',1,'axbaxb',null);test('axa',1,'qxqxq',null);test('axb',1,'aybazb',null);});
  check('ranking',()=>{test('axb',1,'qxqaxb',4);test('axb',1,'aybqxq',4);test('axb',1,'ayb',1);
    test('axb',1,'ayz',null);test('xb',0,'yb',null);test(['','x','b'],1,['','y','b'],null);});
  check('index',()=>{for(const i of [-1,NaN,1.1,Infinity])test('x',0,'x',null,i);
    test('x',0,'x',0,10);test('x',0,'x',null,11);test('x',0,'q'.repeat(10)+'x',10);test('x',0,'q'.repeat(11)+'x',null);});
  check('legacy',()=>{const loc=m.createParagraphLocation('b','c',paras('axb'),1);const ps=paras('qxq');
    eq(m.findParagraphProd(loc,ps),null);eq(m.findParagraphDev(loc,ps)===ps[1],true);
    eq(loc.tertiaryKey.prev,m.computeShortHash('q'));});
} else if(task==='I') {
  const paras=s=>Object.freeze([...s].map(content=>Object.freeze({content})));
  const solve=(a,b)=>m.stableParagraphMap(paras(a),paras(b));
  // Enumerate alignments by choosing a subsequence in each input, no DP or path counting.
  function oracle(a,b){
    let best=-1, shared;
    const map=Array(a.length).fill(null);
    function visit(i,j,n){
      if(n>best){best=n;shared=map.slice();}
      else if(n===best)shared=shared.map((x,k)=>x===map[k]?x:null);
      for(let u=i;u<a.length;u++)for(let v=j;v<b.length;v++)if(a[u]===b[v]){
        map[u]=v;visit(u+1,v+1,n+1);map[u]=null;
      }
    }
    visit(0,0,0);return shared;
  }
  check('literal',()=>eq(solve(['',' A','a','b'],['','A','a','B']),[0,null,2,null]));
  check('ambiguous',()=>eq(solve('xxz','xxxz'),[null,null,3]));
  check('optional',()=>eq(solve('abc','bac'),[null,null,2]));
  check('exhaustive',()=>{const words=Array.from({length:63},(_,i)=>(i+1).toString(2).slice(1));
    for(const a of words)for(const b of words)eq(solve(a,b),oracle(a,b),JSON.stringify([a,b]));});
  if(process.argv.includes('--scale'))check('scale',()=>{
    const a=Array.from({length:100000},(_,i)=>String(Math.floor(i/5)));
    const result=solve(a,a);eq(result.length,a.length);eq(result.every((x,i)=>x===i),true);
  });
} else if(task==='J') {
  function verify(rootCommentId,edges){
    const commentsById=Object.fromEntries(edges.map(([id,replyIds])=>[id,Object.freeze({replyIds:Object.freeze([...replyIds])})]));
    const ids=[...Object.keys(commentsById),'missing','toString'];
    const index=m.buildRemovalIndex(Object.freeze({rootCommentId,commentsById:Object.freeze(commentsById)}));
    function reach(skip){const seen=new Set(),stack=[rootCommentId];while(stack.length){
      const v=stack.pop();if(v===skip||seen.has(v)||!Object.hasOwn(commentsById,v))continue;
      seen.add(v);for(const w of commentsById[v].replyIds)stack.push(w);
    }return seen;}
    const before=reach();
    for(const id of ids){const after=reach(id);eq(index.lostCount(id),before.size-after.size);
      for(const t of ids)eq(index.loses(id,t),before.has(t)&&!after.has(t));}
  }
  check('diamond',()=>verify('r',[['r',['a','b']],['a',['c']],['b',['c']],['c',['d']],['d',['a']]]));
  check('keys',()=>{verify('toString',[['a',['b']]]);verify('',[['',['constructor','constructor','toString']],
    ['constructor',['__proto__']],['__proto__',['']],['z',['z']]]);});
  check('exhaustive',()=>{const ids=['a','b','c','d'];for(let mask=0;mask<65536;mask++){
    verify('a',ids.map((id,i)=>[id,ids.filter((_,j)=>mask&(1<<(i*4+j)))]));
  }});
  check('snapshot',()=>{const t={rootCommentId:'r',commentsById:{r:{replyIds:['x']},x:{replyIds:[]}}};
    const idx=m.buildRemovalIndex(t);t.commentsById.r.replyIds=[];delete t.commentsById.x;
    eq(idx.lostCount('r'),2);eq(idx.loses('r','x'),true);});
  if(process.argv.includes('--scale'))check('chain',()=>{const commentsById={};
    for(let i=0;i<100000;i++)commentsById[i]={replyIds:i<99999?[String(i+1)]:[]};
    const idx=m.buildRemovalIndex({rootCommentId:'0',commentsById});
    for(let i=0;i<100000;i++){eq(idx.lostCount(String(i)),100000-i);eq(idx.loses(String(i),'99999'),true);}
  });
} else if(task==='K') {
  const key='reader_scroll:PSSJ', book='PSSJ';
  const rec=(chapter,updatedAt,scrollTop=1)=>({chapter,updatedAt,scrollTop,scrollHeight:80,clientHeight:40});
  const get=c=>m.getReaderScroll(book,c), save=(...args)=>m.setReaderScroll(book,rec(...args));
  let value, writes, denyRead=false;
  const seed=x=>{value=JSON.stringify(x);writes=0;denyRead=false;};
  const entries=()=>JSON.parse(value).entries;
  globalThis.window={localStorage:{getItem(k){if(denyRead)throw Error('blocked');return k===key?value:null;},
    setItem(k,v){writes++;if(k===key)value=v;},removeItem(k){if(k===key)value=null;}}};
  check('migration',()=>{seed(rec(' AABBCCDD ',2));eq(get(),rec('aabbccdd',2));eq(get('absent'),null);eq(writes,0);
    save('new',3);eq(JSON.parse(value),{version:2,entries:[rec('new',3),rec('aabbccdd',2)]});});
  check('rank',()=>{seed({version:2,entries:[rec('a\\b#',4),rec('z',9),rec('a/b_',4,7),rec('q',1)]});
    eq(get('a/b_'),rec('a/b_',4));eq(get(),rec('z',9));save('a/b_',9,8);eq(get(),rec('a/b_',9,8));});
  check('late',()=>{seed(rec('a',1));save('b',4);save('c',3);save('d',2);save('b',1);save('e',0);
    eq(entries(),[rec('b',4),rec('c',3),rec('d',2)]);});
  check('malformed',()=>{seed({version:2,entries:[null,{},rec(1,5),rec('b',4,-5),rec('a',1)]});
    eq(get(),rec('b',4,0));save('c',Infinity);save('d',6,Infinity);eq(get(),rec('b',4,0));
    value=JSON.stringify(rec('a',123)).replace('123','1e999');eq(get(),null);});
  check('future and clear',()=>{seed({version:8,entries:[]});save('b',4);eq(writes,0);m.clearReaderScroll(book);eq(value,null);});
  check('blocked read',()=>{seed(rec('a',10));denyRead=true;eq(get(),null);save('b',4);eq(writes,0);});
} else if(task==='L') {
  const base=await load();
  const opts=Object.freeze(['a:a','a:b','s:x','s:y','c:z','red','absent']);
  const images=Object.freeze([{},...Array.from({length:64},(_,mask)=>Object.freeze({tags:Object.freeze(
    opts.slice(0,6).filter((_,i)=>mask&(1<<i)).flatMap(t=>[t.toUpperCase(),` ${t} `,'!'])
  )}))]);
  function verify(active){
    const result=m.countGalleryToggleResults(images,Object.freeze(active),opts);
    eq(result instanceof Map,true);
    for(const option of opts){
      const next=base.toggleGalleryTagSelection(active,option);
      const n=images.filter(image=>next.every(tag=>image.tags?.map(base.normalizeGalleryTag).includes(tag))).length;
      eq(result.get(option),n,JSON.stringify([active,option]));
    }
  }
  check('add/remove',()=>{verify([]);verify(['red']);verify(['c:z','red']);});
  check('replacement',()=>{verify(['a:b','s:y','red']);verify(['a:a','c:z']);});
  check('stale and normalized',()=>{verify(['absent']);verify(['a:a','s:y','absent']);
    for(let mask=0;mask<128;mask++)verify(base.parseActiveGalleryTags(new URLSearchParams({tags:opts.filter((_,i)=>mask&(1<<i)).join(',')})));});
} else throw Error('unknown task');
