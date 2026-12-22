const {test} = require("node:test");
const assert = require("node:assert/strict");
const {matches,compare} = require("../site/notes.js");
const a={id:"a",mode:"finance",tags:["AOCI","銀行監理"],search:"Ｂａｓｅｌ III 資本緩衝 未實現損益",created:1,updated:3};
const b={id:"b",mode:"general",tags:["AI"],search:"一般知識",created:2,updated:2};
test("case, width, Chinese substring and all terms",()=>{
  assert.equal(matches(a,{query:"basel 未實現",mode:"",tag:""}),true);
  assert.equal(matches(a,{query:"basel 不存在",mode:"",tag:""}),false);
});
test("mode and exact tag intersect with query",()=>{
  assert.equal(matches(a,{query:"資本",mode:"finance",tag:"AOCI"}),true);
  assert.equal(matches(a,{query:"資本",mode:"general",tag:"AOCI"}),false);
  assert.equal(matches(a,{query:"資本",mode:"finance",tag:"AOC"}),false);
  assert.equal(matches(b,{query:"",mode:"",tag:""}),true);
});
test("three date orders and deterministic ties",()=>{
  assert.deepEqual([a,b].sort((x,y)=>compare(x,y,"created-desc")).map(x=>x.id),["b","a"]);
  assert.deepEqual([a,b].sort((x,y)=>compare(x,y,"created-asc")).map(x=>x.id),["a","b"]);
  assert.deepEqual([a,b].sort((x,y)=>compare(x,y,"updated-desc")).map(x=>x.id),["a","b"]);
  assert.equal(compare(a,{...a,id:"b"},"updated-desc"),-1);
});

test("reflection copy is plain text and retains question order", () => {
    const {composeReflection} = require("../site/notes-reader.js");
    assert.equal(composeReflection(["問題一","問題二"],["答案一 <script>", " 答案二 "]), "問題一\n答案一 <script>\n\n問題二\n答案二");
    assert.equal(composeReflection(["問題"],[]), "問題\n");
});

test("primary general domain intersects search and tags, excludes related-domain-only and other modes",()=>{
  const p={...b,domain:"philosophy",tags:["心理學"],search:"定心哲學 心理與行為"};
  const q={...b,domain:"psychology-behavior",tags:["心理學"],search:"心理與行為 哲學與思想"};
  assert.equal(matches(p,{query:"心理",mode:"general",domain:"philosophy",tag:"心理學"}),true);
  assert.equal(matches(q,{query:"哲學",mode:"general",domain:"philosophy",tag:"心理學"}),false);
  assert.equal(matches({...a,domain:"philosophy"},{query:"",mode:"",domain:"philosophy",tag:""}),false);
  assert.equal(matches(q,{query:"哲學",mode:"general",domain:"",tag:""}),true);
  assert.equal(matches(p,{query:"定心",mode:"general",domain:"philosophy",tag:"不相關"}),false);
  assert.equal(matches({...b,domain:"unclassified"},{query:"",mode:"general",domain:"unclassified",tag:""}),true);
});
