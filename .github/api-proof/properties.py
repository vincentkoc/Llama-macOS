import csv, http.server, io, json, pathlib, random, subprocess, threading
root = pathlib.Path(__file__).resolve().parent
repo = root.parents[1]
cases = []
def add(arguments=(), environment=None, allowed=(), **extra):
    cases.append(dict(arguments=list(arguments), environment=environment or {}, workingDirectory=str(root), allowed=list(allowed), **extra))
def row(fields):
    stream = io.StringIO()
    csv.writer(stream, lineterminator='').writerow(fields)
    return stream.getvalue()
add()
add(['--api-key', 'fixture-primary'], allowed=['fixture-primary'])
add(['--api_key', 'fixture-underscore'], allowed=['fixture-underscore'])
add(['--api-key', ''], allowed=[])
add(['--api-key', ',,fixture-later'], allowed=['fixture-later'])
add(['--api-key', 'fixture-a', '--api-key', 'fixture-b'], allowed=['fixture-a','fixture-b'])
add(environment={'LLAMA_API_KEY':'fixture-env'}, allowed=['fixture-env'])
add(['--api-key','fixture-argv'], {'LLAMA_API_KEY':'fixture-env'}, ['fixture-argv','fixture-env'])
keys = root/'keys.txt'
keys.write_text('\n# comment\nfixture-file\nfixture-other\n')
add(['--api-key-file',str(keys)], allowed=['fixture-file','fixture-other'])
add(['--api-key-file','keys.txt'], allowed=['fixture-file','fixture-other'])
add(environment={'LLAMA_ARG_API_KEY_FILE':str(keys)}, allowed=['fixture-file','fixture-other'])
empty = root/'empty-keys.txt'
empty.write_text('\n# no keys\n')
add(['--api-key-file',str(empty),'--api-key','fixture-fallback'], allowed=['fixture-fallback'])
# A live client keeps the file contents captured when its server was launched.
snapshot = root/'snapshot-keys.txt'
snapshot.write_text('fixture-before\n')
add(['--api-key-file',str(snapshot)], allowed=['fixture-before'], rewritePath=str(snapshot), rewriteValue='fixture-after\n')
randomizer = random.Random(129)
for _ in range(80):
    fields = [''.join(randomizer.choice('abcDEF012,-_"') for _ in range(randomizer.randrange(1,18))) for _ in range(randomizer.randrange(1,5))]
    fields = [''] * randomizer.randrange(3) + fields
    add(['--api-key',row(fields)], allowed=[field for field in fields if field])
class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self): self.respond()
    def do_POST(self): self.respond()
    def respond(self):
        size=int(self.headers.get('Content-Length',0))
        if size: self.rfile.read(size)
        observed.append(self.headers.get('Authorization'))
        body=b'{"data":[]}'
        self.send_response(200)
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def log_message(self,*args): pass
source=repo/'Llama/Server/LlamaServerAPI.swift'
baseline=root/'BaselineAPI.swift'
baseline.write_bytes(subprocess.check_output(['git','show','a3693358f43373b9e91bf43f3522ba97529a512f:Llama/Server/LlamaServerAPI.swift'],cwd=repo))
for name,api,defines in [('baseline',baseline,['-D','BASELINE']),('fixed',source,[])]:
    snapshot.write_text('fixture-before\n')
    executable=root/('properties-'+name)
    subprocess.run(['swiftc','-swift-version','5','-parse-as-library',*defines,str(api),str(root/'Properties.swift'),'-o',str(executable)],check=True)
    observed=[]
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler)
    thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
    inputs=root/'cases.json'; inputs.write_text(json.dumps(cases))
    try:
        result=subprocess.run([str(executable),str(server.server_port),str(inputs)],capture_output=True,text=True,timeout=30)
        assert result.returncode==0,result.stderr
    finally:
        server.shutdown(); server.server_close(); thread.join()
    assert len(observed)==4*len(cases),(len(observed),len(cases))
    failures=[]
    for i,case in enumerate(cases):
        accepted={'Bearer '+value for value in case['allowed']} if case['allowed'] else {None}
        if any(header not in accepted for header in observed[i*4:i*4+4]): failures.append(i)
    print(f'{name}: {len(cases)} configurations, {len(observed)} requests, {len(failures)} failing configurations')
    if name=='baseline': assert len(failures)==91,failures
    else: assert not failures,failures
