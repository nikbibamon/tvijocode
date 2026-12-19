import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const files=['windows','macos','linux'].map(x=>`.github/workflows/candidate-native-${x}.yml`);
test('native candidates are manual, pin one version and source, and cannot publish',()=>{
 for(const file of files){
  const text=readFileSync(file,'utf8');
  assert.match(text,/workflow_dispatch:\s*\{\}/,file);
  assert.match(text,/RELEASE_VERSION:\s*"1\.140\.07217"/,file);
  assert.match(text,/python3 tvijo\/prepare_candidate\.py/,file);
  assert.match(text,/github\.sha/,file);
  assert.doesNotMatch(text,/contents:\s*write/,file);
  assert.doesNotMatch(text,/run:\s*\.\/release\.sh\s*$/m,file);
  assert.match(text,/actions\/upload-artifact@/,file);
 }
});
test('each proposed platform tests its own final artifact',()=>{
 const [win,mac,linux]=files.map(p=>readFileSync(p,'utf8'));
 assert.match(win,/smoke_windows\.sh/);assert.match(win,/smoke_windows_installer\.py/);
 assert.match(mac,/smoke_unix_candidate\.py macos/);
 assert.match(linux,/smoke_unix_candidate\.py linux/);
 assert.match(linux,/xvfb-run/);
 const extension=JSON.parse(readFileSync('tvijo/candidate-extension.json','utf8'));
 assert.equal(extension.id,'tvijo.tvijo-dshrem');
 assert.equal(extension.version,'0.10.48');
 assert.equal(extension.sha256,'25e0340700f28fd4a99d6727352a240e18952b548445d34848039e0ec59837fe');
 assert.equal(extension.commit,'1c47cc97dcb40cc0cfb1f1d0b58b436f3dc91cca');
 assert.equal((linux.match(/python3 tvijo\/prepare_candidate\.py/g)||[]).length,3);
 assert.equal((linux.match(/name: remdesk-vsix/g)||[]).length,2);
 assert.match(linux,/prepare_candidate\.py --from-artifact/);
});

test('both Windows acceptance probes compile before running on a native host', async () => {
 const { Script } = await import('node:vm');
 for(const kind of ['zip', 'installer']){
  const code=readFileSync('tvijo/smoke_windows_'+kind+'.py','utf8');
  const probe=code.match(/'test\.js'\).write_text\(r'''([\s\S]+?)''', encoding='utf-8'\)/);
  assert.ok(probe,kind);
  assert.match(probe[1],/tvijo\.serverSessions/);
  assert.match(probe[1],/tvijo\.remdeskInbox/);
  new Script(probe[1]);
 }
});
