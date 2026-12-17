import http.server
import json
import os
import queue
import socket
import socketserver
import threading
import time
from typing import Optional

from THOTH_KHEPRI_X.agents.coding_team import THOTHCodingTeam
from THOTH_KHEPRI_X.agents.swarm import SwarmOrchestrator
from THOTH_KHEPRI_X.core.ambient import AmbientProactiveEngine
from THOTH_KHEPRI_X.core.reasoning import NeuroSymbolicPlanner
from THOTH_KHEPRI_X.core.model_gateway import ModelGateway
from THOTH_KHEPRI_X.core.router import SiliconAwareModelRouter, read_live_resources
from THOTH_KHEPRI_X.founder.control import SovereignFounderControl
from THOTH_KHEPRI_X.governance.audit import (
    DEFAULT_DB_PATH,
    append_audit,
    get_connection,
    init_db,
    is_kill_switch_active,
    verify_merkle_chain,
)
from THOTH_KHEPRI_X.infrastructure.bus_client import EventBusClient
from THOTH_KHEPRI_X.cognitive import DocumentMemoryFabric
from THOTH_KHEPRI_X.memory.fabric import PrimaryMemoryFabric
from THOTH_KHEPRI_X.memory.integration import CognitiveMemoryIntegration
from THOTH_KHEPRI_X.qx.research import QXDiscoveryEngine
from THOTH_KHEPRI_X.creative_studio.studio import CreativeStudio
from THOTH_KHEPRI_X.evolution.sandbox import EvolutionProposal, SelfEvolutionEngine
from THOTH_KHEPRI_X.infrastructure.p2p_scheduler import ComputeNode, ScheduleRequest, TrustAwareComputeScheduler
from THOTH_KHEPRI_X.qx.domains import DiscoverySubmission, ScientificEcosystemHub
from THOTH_KHEPRI_X.security.backup_recovery import create_verified_snapshot
from THOTH_KHEPRI_X.cognitive import DocumentMemoryFabric
from THOTH_KHEPRI_X.memory.fabric import PrimaryMemoryFabric
from THOTH_KHEPRI_X.security.os_guard import ALLOWED_OS_ACTIONS, execute_guarded_os_action
from THOTH_KHEPRI_X.world.digital_twin import PredictiveDigitalTwin, SimulationScenario

DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>T.H.O.T.H. KHEPRI-X // OPPO CPH2811 Sovereign Console</title>
<style>
  :root { --bg:#0b0f14; --panel:#121923; --border:#243244; --text:#e6edf3; --muted:#8b9bb4; --accent:#22d3ee; --ok:#22c55e; --danger:#ef4444; }
  * { box-sizing:border-box; }
  body { margin:0; font-family:ui-monospace,SFMono-Regular,Menlo,monospace; background:var(--bg); color:var(--text); padding:16px; }
  header { display:flex; flex-wrap:wrap; gap:10px; align-items:center; justify-content:space-between; border-bottom:1px solid var(--border); padding-bottom:12px; margin-bottom:16px; }
  h1 { font-size:1.05rem; margin:0; color:var(--accent); }
  .badges { display:flex; flex-wrap:wrap; gap:6px; }
  .badge { padding:4px 8px; border-radius:4px; font-size:0.72rem; font-weight:700; border:1px solid var(--border); }
  .ok { color:var(--ok); border-color:var(--ok); }
  .danger { color:var(--danger); border-color:var(--danger); }
  .grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(290px,1fr)); gap:14px; }
  .card { background:var(--panel); border:1px solid var(--border); border-radius:8px; padding:14px; }
  .card h2 { margin:0 0 10px 0; font-size:0.82rem; color:var(--muted); text-transform:uppercase; letter-spacing:0.06em; }
  .row { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:10px; }
  input, select, textarea, button { font-family:inherit; font-size:0.82rem; border-radius:6px; border:1px solid var(--border); padding:8px 10px; }
  select { background:#090d12; color:var(--text); }
  textarea { width:100%; background:#090d12; color:var(--text); resize:vertical; }
  input { flex:1; min-width:140px; background:#090d12; color:var(--text); }
  button { background:#164e63; color:#ecfeff; cursor:pointer; font-weight:700; }
  button.stop { background:#7f1d1d; color:#fef2f2; }
  button.okbtn { background:#14532d; color:#f0fdf4; }
  pre, .list { margin:0; font-size:0.78rem; line-height:1.45; max-height:240px; overflow:auto; white-space:pre-wrap; word-break:break-word; }
  .item { padding:6px 0; border-bottom:1px dashed var(--border); }
</style>
</head>
<body>
<header>
  <h1>T.H.O.T.H. KHEPRI-X // OPPO CPH2811 (MT6899)</h1>
  <div class="badges">
    <span class="badge" id="merkleBadge">MERKLE: ...</span>
    <span class="badge" id="killBadge">KILL SWITCH: ...</span>
    <span class="badge" id="busBadge">RUST BUS: ...</span>
    <span class="badge" id="llamaBadge">LLAMA: ...</span>
  </div>
</header>
<div class="card" style="margin-bottom:14px;">
  <h2>Founder Command & Task Dispatch</h2>
  <div class="row">
    <button onclick="clearChat()">Clear Chat</button>
  </div>
  <div class="row">
    <input id="taskInput" placeholder="e.g. Check kernel_info, Propose hypothesis on MT6899, or Deploy..." />
    <button onclick="sendTask()">Dispatch</button>
    <button onclick="createBackup()">Backup Snapshot</button>
    <button class="stop" onclick="triggerKillSwitch()">KILL SWITCH</button>
  </div>
  <div id="statusMsg" style="font-size:0.78rem;color:var(--muted);"></div>
</div>
<div class="card" style="margin-bottom:14px;">
  <h2>Local AI Response (Qwen2.5-1.5B // Full Output)</h2>
  <div id="aiMeta" style="font-size:0.74rem;color:var(--accent);margin-bottom:6px;">Idle</div>
  <pre id="aiReplyBox" style="max-height:280px;">Waiting for task dispatch...</pre>
</div>
<div class="card" style="margin-bottom:14px;">
  <h2>Founder Cryptographic Gate (Approve LVL 5-6 / Release Kill Switch)</h2>
  <div class="row">
    <input id="reqIdInput" placeholder="Request ID (for Approve)" />
    <input id="nonceInput" placeholder="Nonce" />
    <input id="sigInput" placeholder="HMAC Signature from founder_sign.py" />
    <button class="okbtn" onclick="approveRequest()">Approve Req</button>
    <button onclick="releaseKillSwitch()">Release Kill Switch</button>
  </div>
</div>
<div class="grid">
  <div class="card"><h2>Live Hardware & Merkle</h2><pre id="telemetryBox">Loading...</pre></div>
  <div class="card"><h2>Task Queue</h2><div class="list" id="tasksBox"></div></div>
  <div class="card"><h2>Neuro-Symbolic & Epistemic Plans</h2><div class="list" id="mctsBox"></div></div>
  <div class="card"><h2>Swarm Auction & Red-Team</h2><div class="list" id="auctionBox"></div></div>
  <div class="card"><h2>Cognitive Memory & Dreams</h2><div class="list" id="memoryBox"></div></div>
  <div class="card"><h2>QX Discovery Hypotheses</h2><div class="list" id="qxBox"></div></div>
  <div class="card"><h2>Pending Founder Approvals (LVL 5-6)</h2><div class="list" id="approvalsBox"></div></div>
  <div class="card"><h2>Ambient Proactive Notices</h2><div class="list" id="ambientBox"></div></div>
  <div class="card">
    <h2>Digital Twin What-If Simulator</h2>
    <div class="row">
      <input id="twinName" value="qwen2.5_4agents" placeholder="Scenario" />
      <input id="twinRam" type="number" value="1400" placeholder="Model RAM MB" />
      <input id="twinAgents" type="number" value="4" placeholder="Agents" />
      <button onclick="runTwin()">Simulate</button>
    </div>
    <div class="list" id="twinBox"></div>
  </div>
  <div class="card">
    <h2>Code AST Security Reviewer</h2>
    <textarea id="codeInput" rows="3" placeholder="Paste Python snippet to audit AST..."></textarea>
    <div class="row" style="margin-top:8px;"><button onclick="reviewCode()">Audit Python AST</button></div>
    <pre id="codeResultBox">Ready.</pre>
  </div>
  <div class="card">
    <h2>QX 5-Domain Scientific Hub</h2>
    <div class="row">
      <select id="qxDomain">
        <option value="TSI">TSI (Physics/Systems)</option>
        <option value="TSI-NANO">TSI-NANO (High-Risk)</option>
        <option value="SDEI">SDEI (Biosystems LVL6)</option>
        <option value="CASI">CASI (Astro/Cosmic)</option>
        <option value="ETIR">ETIR (Technosignature)</option>
      </select>
      <input id="qxObs" placeholder="Verified observation..." />
      <input id="qxHyp" placeholder="Falsifiable hypothesis..." />
      <button onclick="submitQx()">Submit QX</button>
    </div>
    <pre id="qxSubmitBox">Ready.</pre>
  </div>
  <div class="card">
    <h2>Creative Studio (SVG Tokens)</h2>
    <div class="row">
      <input id="svgTitle" value="THOTH KHEPRI-X" placeholder="Title" />
      <input id="svgSub" value="OPPO CPH2811 Sovereign Core" placeholder="Subtitle" />
      <button onclick="exportSvg()">Render SVG</button>
    </div>
    <img id="svgPreview" alt="SVG Preview" style="max-width:100%;display:none;margin-bottom:8px;border-radius:6px;" />
    <div class="list" id="artifactsBox"></div>
  </div>
  <div class="card">
    <h2>Evolution Sandbox (LVL 6 Gate)</h2>
    <div class="row">
      <input id="evoId" value="evo_001" placeholder="Proposal ID" />
      <input id="evoPath" value="THOTH_KHEPRI_X/core/helper.py" placeholder="Target path" />
      <input id="evoReason" value="Pure helper utility" placeholder="Rationale" />
    </div>
    <textarea id="evoCode" rows="2">def health_ok() -> bool:
    return True</textarea>
    <div class="row" style="margin-top:8px;"><button onclick="proposeEvolution()">Run Sandbox Compile</button></div>
    <div class="list" id="evolutionBox"></div>
  </div>
  <div class="card">
    <h2>Active Dream & P2P Trust Scheduler</h2>
    <div class="row">
      <button onclick="runDream()">Consolidate Memory Dream</button>
      <button onclick="testScheduler()">Test P2P Node (Sens=5)</button>
    </div>
    <pre id="opsResultBox">Ready.</pre>
  </div>
</div>
<script>
function escFull(s){
  return String(s ?? '').replace(/[&<>"]/g, x => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[x]));
}
function esc(s){
  const t = String(s ?? '');
  const c = t.length > 180 ? t.slice(0, 180) + '...' : t;
  return escFull(c);
}
function render(d){
  const mb = document.getElementById('merkleBadge');
  mb.textContent = d.merkle.valid ? 'MERKLE: VALID ('+d.merkle.count+')' : 'MERKLE: TAMPERED';
  mb.className = 'badge ' + (d.merkle.valid ? 'ok' : 'danger');
  const kb = document.getElementById('killBadge');
  kb.textContent = d.kill_switch_active ? 'KILL SWITCH: ACTIVE' : 'KILL SWITCH: ARMED';
  kb.className = 'badge ' + (d.kill_switch_active ? 'danger' : 'ok');
  const bb = document.getElementById('busBadge');
  bb.textContent = d.rust_bus_online ? 'RUST BUS: ONLINE' : 'RUST BUS: OFFLINE';
  bb.className = 'badge ' + (d.rust_bus_online ? 'ok' : 'danger');
  const lb = document.getElementById('llamaBadge');
  const lOn = Boolean(d.resources && d.resources.llama_server_online);
  lb.textContent = lOn ? 'LLAMA: ONLINE' : 'LLAMA: OFFLINE';
  lb.className = 'badge ' + (lOn ? 'ok' : 'danger');

  if(d.latest_ai_reply && d.latest_ai_reply.reply){
    document.getElementById('aiMeta').textContent = `#${d.latest_ai_reply.task_id} | ${d.latest_ai_reply.provider} | ${d.latest_ai_reply.timestamp}`;
    document.getElementById('aiReplyBox').textContent = d.latest_ai_reply.reply;
  }

  document.getElementById('telemetryBox').textContent = JSON.stringify({
    ram_total_mb: d.resources.ram_total_mb,
    ram_available_mb: d.resources.ram_available_mb,
    llama_cli_ready: d.resources.llama_cli_ready,
    llama_server_online: d.resources.llama_server_online,
    registered_models: d.resources.models,
    merkle_root: d.merkle.root
  }, null, 2);

  document.getElementById('tasksBox').innerHTML = (d.task_queue||[]).map(t =>
    `<div class="item"><b>#${esc(t.task_id)} [${esc(t.status)}]</b> ${esc(t.agent)}<br>${esc(t.payload)}</div>`
  ).join('') || 'No tasks yet.';

  document.getElementById('mctsBox').innerHTML = (d.mcts_logs||[]).map(m =>
    `<div class="item"><b>[${esc(m.conf)}]</b> ${esc(m.goal)}<br><i>${esc(m.action)}</i></div>`
  ).join('') || 'No reasoning logs.';

  document.getElementById('auctionBox').innerHTML = (d.auction_logs||[]).map(a =>
    `<div class="item"><b>${esc(a.winner)}</b> (${esc(a.score)})<br>${esc(a.payload)}</div>`
  ).join('') || 'No auction logs.';

  document.getElementById('memoryBox').innerHTML = (d.memories||[]).map(m =>
    `<div class="item"><b>[${esc(m.source_type)}]</b> ${esc(m.topic_key)}<br>${esc(m.content)}</div>`
  ).join('') || 'No memories yet.';

  document.getElementById('qxBox').innerHTML = (d.qx_hypotheses||[]).map(q =>
    `<div class="item"><b>QX#${esc(q.id)} [${esc(q.domain)}] ${esc(q.stage)}</b><br>${esc(q.statement)}</div>`
  ).join('') || 'No hypotheses yet.';

  document.getElementById('approvalsBox').innerHTML = (d.approval_requests||[]).map(r =>
    `<div class="item"><b>REQ #${esc(r.id)} LVL${esc(r.risk_level)} [${esc(r.status)}]</b> ${esc(r.action)}<br>nonce: <code>${esc(r.nonce)}</code></div>`
  ).join('') || 'None pending.';

  // Render chat history
  const chatBox = document.getElementById('chatHistoryBox');
  const history = d.chat_history || [];
  if (history.length === 0) {
    chatBox.textContent = 'No messages yet.';
  } else {
    chatBox.innerHTML = history.map((m, idx) => {
      const isUser = m.role === 'user';
      const color = isUser ? 'var(--accent)' : 'var(--ok)';
      const label = isUser ? 'USER' : 'AI';
      return `<div class="item" style="border-left:3px solid ${color}; padding-left:8px; margin-bottom:6px;">
        <b style="color:${color}">${label}</b> <span style="color:var(--muted);font-size:0.7rem;">#${idx+1}</span><br>${esc(m.content)}
      </div>`;
    }).join('');
    chatBox.scrollTop = chatBox.scrollHeight;
  }

  document.getElementById('ambientBox').innerHTML = (d.ambient_notices||[]).map(n =>
    `<div class="item"><b>[${esc(n.severity)}] ${esc(n.code)}</b><br>${esc(n.message)}</div>`
  ).join('') || 'No active notices.';

  document.getElementById('twinBox').innerHTML = (d.digital_twin_runs||[]).map(t =>
    `<div class="item"><b>${esc(t.scenario)} [${esc(t.swap_risk)}]</b><br>${esc(t.summary)}</div>`
  ).join('') || 'No simulations yet.';

  document.getElementById('artifactsBox').innerHTML = (d.creative_artifacts||[]).map(a =>
    `<div class="item"><b>#${esc(a.id)} [${esc(a.type)}]</b> ${esc(a.title)} (${esc(a.time)})</div>`
  ).join('') || 'No artifacts yet.';

  document.getElementById('evolutionBox').innerHTML = (d.evolution_proposals||[]).map(e =>
    `<div class="item"><b>${esc(e.id)} [${esc(e.status)}]</b> ${esc(e.target_path)} (sandbox=${esc(e.sandbox_passed)})</div>`
  ).join('') || 'No evolution proposals.';
}
async function sendTask(){
  const inp = document.getElementById('taskInput');
  const payload = inp.value.trim();
  if(!payload) return;
  // Build context from server-provided chat history (last 6 turns)
  const context = (currentState.chat_history || []).slice(-6);
  document.getElementById('statusMsg').textContent = 'Dispatching to local runtime...';
  const r = await fetch('/task/add',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({payload, context})});
  const res = await r.json();
  document.getElementById('statusMsg').textContent = JSON.stringify({status: res.status, task_id: res.task_id, task_status: res.task_status});
  if(res.reply){
    document.getElementById('aiMeta').textContent = `Task #${res.task_id} (${res.task_status})`;
    document.getElementById('aiReplyBox').textContent = res.reply;
  }
  inp.value='';
}
async function runTwin(){
  const scenario_name = document.getElementById('twinName').value.trim() || 'what_if';
  const model_ram_mb = Number(document.getElementById('twinRam').value || 1400);
  const concurrent_agents = Number(document.getElementById('twinAgents').value || 4);
  const r = await fetch('/twin/simulate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({scenario_name,model_ram_mb,concurrent_agents})});
  document.getElementById('statusMsg').textContent = JSON.stringify(await r.json());
}
async function reviewCode(){
  const code = document.getElementById('codeInput').value;
  if(!code.trim()) return;
  const r = await fetch('/code/review',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({code})});
  document.getElementById('codeResultBox').textContent = JSON.stringify(await r.json(), null, 2);
}
async function submitQx(){
  const domain = document.getElementById('qxDomain').value;
  const observation = document.getElementById('qxObs').value.trim();
  const hypothesis_statement = document.getElementById('qxHyp').value.trim();
  if(!observation || !hypothesis_statement) return;
  const r = await fetch('/qx/submit',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({domain,observation,hypothesis_statement,quality_score:0.85})});
  document.getElementById('qxSubmitBox').textContent = JSON.stringify(await r.json(), null, 2);
}
async function exportSvg(){
  const title = document.getElementById('svgTitle').value.trim() || 'THOTH KHEPRI-X';
  const subtitle = document.getElementById('svgSub').value.trim() || 'Sovereign Core';
  const r = await fetch('/studio/svg',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title,subtitle})});
  const res = await r.json();
  if(res.svg){
    const img = document.getElementById('svgPreview');
    img.src = 'data:image/svg+xml;utf8,' + encodeURIComponent(res.svg);
    img.style.display = 'block';
  }
}
async function proposeEvolution(){
  const proposal_id = document.getElementById('evoId').value.trim() || 'evo_001';
  const target_path = document.getElementById('evoPath').value.trim();
  const rationale = document.getElementById('evoReason').value.trim() || 'Sandbox check';
  const candidate_code = document.getElementById('evoCode').value;
  const r = await fetch('/evolution/propose',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({proposal_id,target_path,rationale,candidate_code})});
  document.getElementById('statusMsg').textContent = JSON.stringify(await r.json());
}
async function runDream(){
  const r = await fetch('/memory/dream',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({})});
  document.getElementById('opsResultBox').textContent = JSON.stringify(await r.json(), null, 2);
}
async function testScheduler(){
  const r = await fetch('/scheduler/select',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({data_sensitivity:5})});
  document.getElementById('opsResultBox').textContent = JSON.stringify(await r.json(), null, 2);
}
async function createBackup(){
  document.getElementById('statusMsg').textContent = 'Creating verified SQLite snapshot...';
  const r = await fetch('/system/backup',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({})});
  document.getElementById('statusMsg').textContent = JSON.stringify(await r.json());
}
async function triggerKillSwitch(){
  const r = await fetch('/founder/kill-switch',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({active:true,reason:'UI Emergency Stop'})});
  document.getElementById('statusMsg').textContent = JSON.stringify(await r.json());
}
async function approveRequest(){
  const request_id = Number(document.getElementById('reqIdInput').value.trim());
  const nonce = document.getElementById('nonceInput').value.trim();
  const signature = document.getElementById('sigInput').value.trim();
  const r = await fetch('/founder/approve',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({request_id,nonce,signature})});
  document.getElementById('statusMsg').textContent = JSON.stringify(await r.json());
}
async function releaseKillSwitch(){
  const nonce = document.getElementById('nonceInput').value.trim();
  const signature = document.getElementById('sigInput').value.trim();
  const r = await fetch('/founder/kill-switch',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({active:false,nonce,signature,reason:'UI Signed Release'})});
  document.getElementById('statusMsg').textContent = JSON.stringify(await r.json());
}
const es = new EventSource('/api/stream');
es.onmessage = e => { try { render(JSON.parse(e.data)); } catch(_){} };
let currentState = {};

async function clearChat(){
  await fetch('/chat/clear',{method:'POST'});
  document.getElementById('chatHistoryBox').textContent = 'Chat cleared.';
}

// Capture state for context building
const originalFetchState = async function(){
  const r = await fetch('/api/state');
  currentState = await r.json();
  updateState(currentState);
};
setInterval(originalFetchState, 2000);
originalFetchState();
</script>
</body>
</html>
"""

class ThothRuntime:
    def __init__(
        self,
        db_path: str = DEFAULT_DB_PATH,
        key_path: str = "THOTH_KHEPRI_X/security/.founder_key",
        bus_host: str = "127.0.0.1",
        bus_port: int = 9100,
    ):
        self.db_path = db_path
        self.document_memory = DocumentMemoryFabric(
            db_path=self.db_path
        )
        self.primary_memory = PrimaryMemoryFabric(
            db_path=self.db_path
        )
        self.memory = self.primary_memory
        self.memory_integration = CognitiveMemoryIntegration(
            document_memory=self.document_memory,
            primary_memory=self.primary_memory
        )
        self.key_path = key_path
        init_db(self.db_path)
        self.control = SovereignFounderControl(db_path=self.db_path, key_path=self.key_path)
        self.planner = NeuroSymbolicPlanner()
        self.router = SiliconAwareModelRouter()
        self.gateway = ModelGateway(db_path=self.db_path)
        self.swarm = SwarmOrchestrator()

        self.qx = QXDiscoveryEngine(db_path=self.db_path)
        self.coding_team = THOTHCodingTeam()
        self.digital_twin = PredictiveDigitalTwin(db_path=self.db_path)
        self.ambient = AmbientProactiveEngine(cooldown_seconds=60.0)
        self.evolution = SelfEvolutionEngine(db_path=self.db_path)
        self.sci_hub = ScientificEcosystemHub(db_path=self.db_path)
        self.studio = CreativeStudio(db_path=self.db_path)
        self.scheduler = TrustAwareComputeScheduler()
        self._task_replies: dict[int, str] = {}
        self._latest_ai_reply: Optional[dict] = None
        self._ambient_history: list[dict] = []
        self._chat_history: list[dict] = []
        self.bus = EventBusClient(host=bus_host, port=bus_port, timeout=1.0)
        self.db_lock = threading.Lock()
        self.client_lock = threading.Lock()
        self.sse_clients: list[queue.Queue] = []
        self._stop_event = threading.Event()

    def emit_bus(self, event_type: str, task_id: str, actor: str, payload: dict) -> bool:
        try:
            self.bus.publish(event_type, task_id, actor, payload)
            return True
        except Exception:
            return False

    def bus_online(self) -> bool:
        try:
            self.bus.ping()
            return True
        except Exception:
            return False

    def collect_state(self) -> dict:
        snap = read_live_resources()
        valid, count, root, err = verify_merkle_chain(self.db_path)
        kill_active = is_kill_switch_active(self.db_path)
        with self.db_lock:
            conn = get_connection(self.db_path)
            try:
                tasks = conn.execute(
                    "SELECT task_id, agent_name, task_payload, status FROM task_queue ORDER BY task_id DESC LIMIT 12"
                ).fetchall()
                mcts = conn.execute(
                    "SELECT mcts_id, goal, best_action, confidence, iterations, timestamp "
                    "FROM mcts_reasoning_logs ORDER BY mcts_id DESC LIMIT 5"
                ).fetchall()
                auctions = conn.execute(
                    "SELECT auction_id, task_payload, winning_agent, bid_score, participants_count, timestamp "
                    "FROM swarm_auction_logs ORDER BY auction_id DESC LIMIT 5"
                ).fetchall()
                approvals = conn.execute(
                    "SELECT request_id, actor, action_name, risk_level, nonce, status, reason "
                    "FROM approval_requests ORDER BY request_id DESC LIMIT 5"
                ).fetchall()
                memories = conn.execute(
                    "SELECT id, source_type, topic_key, content, timestamp "
                    "FROM cognitive_memories ORDER BY id DESC LIMIT 5"
                ).fetchall()
                qx_hyps = conn.execute(
                    "SELECT id, domain, statement, epistemic_stage FROM qx_hypotheses ORDER BY id DESC LIMIT 5"
                ).fetchall()
                models = conn.execute(
                    "SELECT model_id, provider, min_ram_mb, status FROM model_registry ORDER BY min_ram_mb ASC"
                ).fetchall()
                twin_runs = conn.execute(
                    "SELECT id, scenario_name, projected_free_ram_mb, swap_risk, recommended, summary, timestamp "
                    "FROM digital_twin_runs ORDER BY id DESC LIMIT 5"
                ).fetchall()
                evol_props = conn.execute(
                    "SELECT proposal_id, target_path, sandbox_passed, status, timestamp "
                    "FROM evolution_proposals ORDER BY timestamp DESC LIMIT 5"
                ).fetchall()
                artifacts = conn.execute(
                    "SELECT id, fmt, title, timestamp "
                    "FROM creative_artifacts ORDER BY id DESC LIMIT 5"
                ).fetchall()
            finally:
                conn.close()

        pending_count = sum(1 for r in approvals if r[5] == "PENDING")
        emitted = self.ambient.evaluate(snap, valid, pending_count)
        for n in emitted:
            self._ambient_history.insert(0, {"code": n.code, "severity": n.severity, "message": n.message})
        self._ambient_history = self._ambient_history[:10]

        return {
            "resources": {
                "ram_total_mb": snap.ram_total_mb,
                "ram_available_mb": snap.ram_available_mb,
                "load_avg_1m": snap.load_avg_1m,
                "battery_percentage": snap.battery_percentage,
                "battery_temperature_c": snap.battery_temperature_c,
                "battery_status": snap.battery_status,
                "llama_cli_ready": snap.llama_cli_available,
                "llama_server_ready": snap.llama_server_available,
                "llama_server_online": self._is_llama_server_online(),
                "models": [{"id": m[0], "provider": m[1], "min_ram_mb": m[2], "status": m[3]} for m in models],
            },
            "merkle": {"valid": valid, "count": count, "root": root, "error": err},
            "kill_switch_active": kill_active,
            "rust_bus_online": self.bus_online(),
            "task_queue": [{"task_id": t[0], "agent": t[1], "payload": t[2], "status": t[3]} for t in tasks],
            "mcts_logs": [
                {"id": m[0], "goal": m[1], "action": m[2], "conf": m[3], "iter": m[4], "time": m[5]} for m in mcts
            ],
            "auction_logs": [
                {"id": a[0], "payload": a[1], "winner": a[2], "score": a[3], "participants": a[4], "time": a[5]}
                for a in auctions
            ],
            "memories": [
                {"id": m[0], "source_type": m[1], "topic_key": m[2], "content": m[3], "time": m[4]} for m in memories
            ],
            "qx_hypotheses": [
                {"id": q[0], "domain": q[1], "statement": q[2], "stage": q[3]} for q in qx_hyps
            ],
            "approval_requests": [
                {"id": r[0], "actor": r[1], "action": r[2], "risk_level": r[3], "nonce": r[4], "status": r[5], "reason": r[6]}
                for r in approvals
            ],
            "latest_ai_reply": self._latest_ai_reply,
            "chat_history": list(self._chat_history),
            "ambient_notices": list(self._ambient_history),
            "digital_twin_runs": [
                {"id": t[0], "scenario": t[1], "projected_free_mb": t[2], "swap_risk": t[3], "recommended": bool(t[4]), "summary": t[5], "time": t[6]}
                for t in twin_runs
            ],
            "evolution_proposals": [
                {"id": e[0], "target_path": e[1], "sandbox_passed": bool(e[2]), "status": e[3], "time": e[4]}
                for e in evol_props
            ],
            "creative_artifacts": [
                {"id": a[0], "type": a[1], "title": a[2], "time": a[3]}
                for a in artifacts
            ],
        }

    def broadcast(self, state: dict) -> None:
        with self.client_lock:
            dead = []
            for q in self.sse_clients:
                try:
                    q.put_nowait(state)
                except Exception:
                    dead.append(q)
            for d in dead:
                if d in self.sse_clients:
                    self.sse_clients.remove(d)

    def _is_llama_server_online(self) -> bool:
        try:
            with socket.create_connection(("127.0.0.1", 8081), timeout=0.15):
                return True
        except OSError:
            return False

    def _format_context_prompt(self, payload: str, context: list[dict], max_turns: int = 6) -> str:
        """Format multi-turn context into a single bounded prompt."""
        # Keep only last N turns to fit context window
        recent = context[-max_turns:] if context else []
        lines: list[str] = []
        for turn in recent:
            role = turn.get("role", "user")
            content = str(turn.get("content", "")).strip()
            if not content:
                continue
            if role == "user":
                lines.append(f"User: {content}")
            elif role == "assistant":
                lines.append(f"Assistant: {content}")
        lines.append(f"User: {payload.strip()}")
        lines.append("Assistant:")
        return "\n\n".join(lines)

    def _generate_grounded_local(self, prompt: str, snap) -> tuple[Optional[str], str]:

        if not self._is_llama_server_online():
            return None, ""
        model_id = self.gateway.get_primary_model_id()
        if not model_id:
            return None, ""
        recalled = self.memory.recall_relevant(prompt, include_synthetic=False, limit=3)
        mem_lines = "\n".join(
            f"- [{m['source_type']}] {m['topic_key']}: {m['content'][:140]}"
            for m in recalled
        )
        grounded_prompt = (
            f"[VERIFIED_DEVICE_STATE] OPPO CPH2811 (MT6899), RAM_avail={round(snap.ram_available_mb, 1)}/{snap.ram_total_mb}MB\n"
            + (f"[RECALLED_MEMORY]\n{mem_lines}\n" if mem_lines else "")
            + f"[FOUNDER_TASK]\n{prompt}"
        )
        try:
            gen = self.gateway.generate(
                grounded_prompt,
                model_id=model_id,
                max_tokens=320,
                snapshot=snap,
                prefer_server=True,
            )
            return gen.text, f"{model_id} ({gen.provider})"
        except PermissionError as exc:
            append_audit("ModelSupplyChain", "SECURITY_ALERT:GATEWAY_BLOCKED", 6, str(exc)[:120], db_path=self.db_path)
            self.emit_bus("SECURITY_ALERT", "gateway", "ModelSupplyChain", {"error": str(exc)[:120]})
            return f"[SECURITY_BLOCK] {exc}", "ModelSupplyChain"
        except Exception:
            return None, ""

    def _detect_allowlisted_os_action(self, payload: str) -> Optional[str]:
        lower = payload.lower()
        for action_name in ALLOWED_OS_ACTIONS:
            if action_name in lower:
                return action_name
        return None

    def process_task(self, task_id: int, payload: str, nonce: str = "", signature: str = "") -> str:
        t_ref = f"task-{task_id}"
        ts = time.strftime("%Y-%m-%d %H:%M:%S")
        snap = read_live_resources()

        if is_kill_switch_active(self.db_path):
            append_audit("RuntimeWorker", f"HALTED_KILL_SWITCH:{t_ref}", 5, payload[:120], db_path=self.db_path)
            self._update_task_status(task_id, "Founder-KillSwitch", "HALTED_KILL_SWITCH")
            self.emit_bus("SECURITY_ALERT", t_ref, "FounderControl", {"reason": "Kill Switch active"})
            return "HALTED_KILL_SWITCH"

        plan = self.planner.plan(payload)
        auction = self.swarm.run_auction(payload, plan.task_category, plan.estimated_risk_level)

        with self.db_lock:
            conn = get_connection(self.db_path)
            try:
                conn.execute(
                    "INSERT INTO swarm_auction_logs (task_payload, winning_agent, bid_score, participants_count, timestamp) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (payload, auction.winning_agent, auction.bid_score, auction.participants_count, ts),
                )
                conn.execute(
                    "INSERT INTO mcts_reasoning_logs (goal, best_action, confidence, iterations, timestamp) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (payload, f"[{plan.epistemic_status}] {plan.dag_steps[0]}", plan.confidence, len(plan.dag_steps), ts),
                )
                conn.commit()
            finally:
                conn.close()

        self.emit_bus(
            "TASK_PLANNED",
            t_ref,
            auction.winning_agent,
            {"category": plan.task_category, "epistemic": plan.epistemic_status, "risk_level": plan.estimated_risk_level},
        )

        if not auction.red_team.passed:
            append_audit(
                "Khepri-Security-Validator",
                f"BLOCKED_RED_TEAM:{t_ref}",
                6,
                ",".join(auction.red_team.findings),
                db_path=self.db_path,
            )
            self._update_task_status(task_id, "Khepri-Security-Validator", "BLOCKED_RED_TEAM")
            self.emit_bus("SECURITY_ALERT", t_ref, "AdversarialRedTeam", {"findings": auction.red_team.findings})
            return "BLOCKED_RED_TEAM"

        route = self.router.route(
            plan.task_category,
            plan.complexity,
            plan.estimated_risk_level,
            founder_cloud_approved=False,
            snapshot=snap,
        )
        self.emit_bus("MODEL_SELECTED", t_ref, "ModelRouter", {"backend": route.selected_backend, "tier": route.model_tier})

        try:
            self.control.authorize_action(
                actor=auction.winning_agent,
                action_name=f"EXECUTE_{plan.task_category}",
                risk_level=plan.estimated_risk_level,
                nonce=nonce,
                signature=signature,
                payload_summary=payload[:120],
            )
        except PermissionError:
            self._update_task_status(task_id, auction.winning_agent, "AWAITING_FOUNDER_APPROVAL")
            self.emit_bus("APPROVAL_REQUIRED", t_ref, auction.winning_agent, {"risk_level": plan.estimated_risk_level})
            return "AWAITING_FOUNDER_APPROVAL"

        reply_text = ""
        os_action = self._detect_allowlisted_os_action(payload)
        if os_action and plan.task_category == "OS_TELEMETRY_OR_ACTION":
            res = execute_guarded_os_action(os_action, self.control, actor=auction.winning_agent, db_path=self.db_path)
            if res["ok"]:
                reply_text = res["output"]
                self.memory.store(
                    "EPISODIC",
                    "VERIFIED_FACT",
                    auction.winning_agent,
                    f"os_{os_action}",
                    res["output"][:240],
                    f"os_guard:{os_action}",
                    confidence=0.98,
                )
        elif plan.task_category == "SCIENTIFIC_DISCOVERY":
            ev_id = self.qx.record_evidence("TSI", payload[:200], f"task:{t_ref}", 0.75)
            self.qx.propose_hypothesis("TSI", payload[:200], [ev_id], uncertainty=0.5)
            self.emit_bus("EVIDENCE_COLLECTED", t_ref, "Khepri-QX-Researcher", {"evidence_id": ev_id})
            ai_reply, provider_label = self._generate_grounded_local(payload, snap)
            if ai_reply:
                reply_text = ai_reply
                self.memory.store(
                    "EPISODIC",
                    "MODEL_OUTPUT",
                    provider_label or "Local-ModelGateway",
                    "qx_analysis",
                    ai_reply,
                    f"task:{t_ref}",
                    confidence=0.72,
                )
                self._latest_ai_reply = {
                    "task_id": task_id,
                    "prompt": payload[:160],
                    "reply": ai_reply,
                    "provider": provider_label,
                    "timestamp": ts,
                }
            else:
                reply_text = f"[QX_DISCOVERY] Evidence #{ev_id} and hypothesis queued under TSI."
        else:
            ai_reply, provider_label = self._generate_grounded_local(payload, snap)
            if ai_reply:
                reply_text = ai_reply
                self.memory.store(
                    "EPISODIC",
                    "MODEL_OUTPUT",
                    provider_label or "Local-ModelGateway",
                    plan.task_category.lower(),
                    ai_reply,
                    f"task:{t_ref}",
                    confidence=0.72,
                )
                self._latest_ai_reply = {
                    "task_id": task_id,
                    "prompt": payload[:160],
                    "reply": ai_reply,
                    "provider": provider_label,
                    "timestamp": ts,
                }
            else:
                reply_text = f"[SYMBOLIC_CORE] {plan.dag_steps[0]}"
                self.memory.store(
                    "EPISODIC",
                    "OBSERVATION",
                    auction.winning_agent,
                    plan.task_category.lower(),
                    payload[:240],
                    f"task:{t_ref}",
                    confidence=plan.confidence,
                )

        self._task_replies[task_id] = reply_text
        if len(self._task_replies) > 50:
            oldest = min(self._task_replies.keys())
            self._task_replies.pop(oldest, None)

        self._update_task_status(task_id, auction.winning_agent, "COMPLETED")
        self.emit_bus("ACTION_COMPLETED", t_ref, auction.winning_agent, {"status": "COMPLETED"})
        return "COMPLETED"

    def get_task_reply(self, task_id: int) -> str:
        return self._task_replies.get(task_id, "")

    def approve_pending_request(self, request_id: int, nonce: str, signature: str) -> dict:
        conn = get_connection(self.db_path)
        try:
            row = conn.execute(
                "SELECT request_id, actor, action_name, risk_level, nonce, status FROM approval_requests WHERE request_id = ?",
                (int(request_id),),
            ).fetchone()
        finally:
            conn.close()

        if not row:
            raise KeyError("APPROVAL_REQUEST_NOT_FOUND")
        _, actor, action_name, risk_level, stored_nonce, status = row
        if status != "PENDING":
            raise ValueError(f"REQUEST_ALREADY_{status}")
        if nonce != stored_nonce or not self.control.verify_signature(action_name, risk_level, nonce, signature):
            append_audit("FounderGate", f"SECURITY_ALERT:INVALID_APPROVAL#{request_id}", 6, nonce, db_path=self.db_path)
            raise PermissionError("INVALID_FOUNDER_SIGNATURE")

        with self.db_lock:
            conn = get_connection(self.db_path)
            try:
                conn.execute("UPDATE approval_requests SET status = 'APPROVED' WHERE request_id = ?", (int(request_id),))
                pending_task = conn.execute(
                    "SELECT task_id FROM task_queue WHERE agent_name = ? AND status = 'AWAITING_FOUNDER_APPROVAL' "
                    "ORDER BY task_id DESC LIMIT 1",
                    (actor,),
                ).fetchone()
                if pending_task:
                    conn.execute(
                        "UPDATE task_queue SET status = 'FOUNDER_APPROVED' WHERE task_id = ?",
                        (pending_task[0],),
                    )
                conn.commit()
            finally:
                conn.close()

        audit_hash = append_audit("Founder", f"APPROVED:{action_name}#{request_id}", risk_level, f"actor={actor}", db_path=self.db_path)
        self.emit_bus("ACTION_AUTHORIZED", f"req-{request_id}", "Founder", {"action": action_name})
        return {"request_id": request_id, "action": action_name, "status": "APPROVED", "audit_hash": audit_hash}

    def _update_task_status(self, task_id: int, agent: str, status: str) -> None:
        with self.db_lock:
            conn = get_connection(self.db_path)
            try:
                conn.execute(
                    "UPDATE task_queue SET status = ?, agent_name = ? WHERE task_id = ?",
                    (status, agent, task_id),
                )
                conn.commit()
            finally:
                conn.close()

    def worker_loop(self) -> None:
        last_telemetry = 0.0
        last_dream = time.time()
        while not self._stop_event.is_set():
            try:
                now = time.time()
                if now - last_telemetry >= 10.0:
                    snap = read_live_resources()
                    ram_used = round(max(snap.ram_total_mb - snap.ram_available_mb, 0.0), 2)
                    cpu_est = round(min(snap.load_avg_1m * 12.5, 100.0), 2)
                    with self.db_lock:
                        conn = get_connection(self.db_path)
                        try:
                            conn.execute(
                                "INSERT INTO telemetry_logs (timestamp, cpu_usage, ram_usage_mb, active_agent_count) "
                                "VALUES (?, ?, ?, ?)",
                                (time.strftime("%Y-%m-%d %H:%M:%S"), cpu_est, ram_used, 6),
                            )
                            conn.execute(
                                "DELETE FROM telemetry_logs WHERE id NOT IN "
                                "(SELECT id FROM telemetry_logs ORDER BY id DESC LIMIT 500)"
                            )
                            conn.commit()
                        finally:
                            conn.close()
                    last_telemetry = now
                    if now - last_dream >= 60.0 and not is_kill_switch_active(self.db_path):
                        self.memory.consolidate_recent_tasks(max_tasks=5)
                        last_dream = now
                    self.broadcast(self.collect_state())
            except Exception as exc:
                print(f"[WORKER ERROR] {exc}")
            self._stop_event.wait(1.0)

def make_handler(runtime: ThothRuntime):
    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def _send_json(self, status_code: int, body: dict, close: bool = False):
            raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            if close:
                self.send_header("Connection", "close")
                self.close_connection = True
            self.end_headers()
            self.wfile.write(raw)

        def _read_validated_json(self):
            if self.headers.get_all("Transfer-Encoding"):
                return None, (400, "TRANSFER_ENCODING_NOT_SUPPORTED")
            lengths = self.headers.get_all("Content-Length")
            if not lengths or len(lengths) != 1:
                return None, (411, "CONTENT_LENGTH_REQUIRED")
            raw_len = lengths[0].strip()
            if not raw_len.isascii() or not raw_len.isdecimal() or len(raw_len) > 10:
                return None, (400, "INVALID_CONTENT_LENGTH")
            length = int(raw_len)
            if length == 0:
                return None, (400, "EMPTY_REQUEST_BODY")
            if length > 16384:
                return None, (413, "REQUEST_BODY_TOO_LARGE")
            ctypes = self.headers.get_all("Content-Type")
            if not ctypes or len(ctypes) != 1:
                return None, (415, "CONTENT_TYPE_REQUIRED")
            if ctypes[0].split(";", 1)[0].strip().lower() != "application/json":
                return None, (415, "UNSUPPORTED_CONTENT_TYPE")
            try:
                raw = self.rfile.read(length)
                data = json.loads(raw.decode("utf-8"))
            except Exception:
                return None, (400, "INVALID_JSON")
            if not isinstance(data, dict):
                return None, (400, "JSON_OBJECT_REQUIRED")
            return data, None

        def do_GET(self):
            try:
                if self.path in ("/", "/index.html"):
                    body = DASHBOARD_HTML.encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                elif self.path == "/health":
                    health = {
                        "status": "OK",
                        "server": "T.H.O.T.H. KHEPRI-X Runtime",
                        "timestamp": time.time()
                    }
                    self._send_json(200, health)
                elif self.path == "/api/state":
                    self._send_json(200, runtime.collect_state())
                elif self.path == "/api/stream":
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Cache-Control", "no-cache")
                    self.send_header("Connection", "keep-alive")
                    self.end_headers()
                    q: queue.Queue = queue.Queue()
                    with runtime.client_lock:
                        runtime.sse_clients.append(q)
                    try:
                        init = runtime.collect_state()
                        self.wfile.write(f"data: {json.dumps(init, ensure_ascii=False)}\n\n".encode("utf-8"))
                        self.wfile.flush()
                        while not runtime._stop_event.is_set():
                            try:
                                st = q.get(timeout=5)
                                self.wfile.write(f"data: {json.dumps(st, ensure_ascii=False)}\n\n".encode("utf-8"))
                                self.wfile.flush()
                            except queue.Empty:
                                self.wfile.write(b": ping\n\n")
                                self.wfile.flush()
                    finally:
                        with runtime.client_lock:
                            if q in runtime.sse_clients:
                                runtime.sse_clients.remove(q)
                else:
                    self._send_json(404, {"status": "ERROR", "error": "NOT_FOUND"})
            except (BrokenPipeError, ConnectionResetError):
                pass

        def do_POST(self):
            try:
                self._handle_post()
            except Exception as exc:
                try:
                    self._send_json(500, {"status": "ERROR", "error": f"INTERNAL: {exc}"}, close=True)
                except Exception:
                    pass

        def _handle_post(self):
            data, err = self._read_validated_json()
            if err:
                self._send_json(err[0], {"status": "ERROR", "error": err[1]}, close=True)
                return

            if self.path == "/qx/submit":
                if is_kill_switch_active(runtime.db_path):
                    self._send_json(423, {"status": "ERROR", "error": "KILL_SWITCH_ACTIVE"}, close=True)
                    return
                domain = str(data.get("domain", "TSI")).strip().upper()
                if domain not in {"TSI", "TSI-NANO", "SDEI", "CASI", "ETIR"}:
                    self._send_json(400, {"status": "ERROR", "error": "INVALID_SCIENTIFIC_DOMAIN"}, close=True)
                    return
                obs = str(data.get("observation", "")).strip()
                hyp = str(data.get("hypothesis_statement", "")).strip()
                if not obs or not hyp:
                    self._send_json(400, {"status": "ERROR", "error": "OBSERVATION_AND_HYPOTHESIS_REQUIRED"}, close=True)
                    return
                try:
                    q_score = float(data.get("quality_score", 0.8))
                except (TypeError, ValueError):
                    self._send_json(400, {"status": "ERROR", "error": "INVALID_QUALITY_SCORE"}, close=True)
                    return
                sub = DiscoverySubmission(
                    domain=domain,
                    observation=obs[:500],
                    provenance=str(data.get("provenance", "FounderUI"))[:120],
                    quality_score=max(0.0, min(1.0, q_score)),
                    hypothesis_statement=hyp[:500],
                    multi_instrument_verified=bool(data.get("multi_instrument_verified", False)),
                    natural_explanation_ruled_out=bool(data.get("natural_explanation_ruled_out", False)),
                )
                with runtime.db_lock:
                    res = runtime.sci_hub.submit_discovery(sub)
                runtime.emit_bus("EVIDENCE_COLLECTED", f"qx-{res['hypothesis_id']}", "ScientificHub", {"domain": domain})
                runtime.broadcast(runtime.collect_state())
                self._send_json(200, {"status": "SUCCESS", **res})
                return

            elif self.path == "/studio/svg":
                if is_kill_switch_active(runtime.db_path):
                    self._send_json(423, {"status": "ERROR", "error": "KILL_SWITCH_ACTIVE"}, close=True)
                    return
                title = str(data.get("title", "THOTH KHEPRI-X")).strip()[:80] or "THOTH KHEPRI-X"
                subtitle = str(data.get("subtitle", "Sovereign Core")).strip()[:120] or "Sovereign Core"
                with runtime.db_lock:
                    svg = runtime.studio.export_svg_badge(title, subtitle)
                runtime.emit_bus("ACTION_COMPLETED", "studio-svg", "CreativeStudio", {"fmt": "SVG"})
                runtime.broadcast(runtime.collect_state())
                self._send_json(200, {"status": "SUCCESS", "svg": svg})
                return

            elif self.path == "/memory/dream":
                if is_kill_switch_active(runtime.db_path):
                    self._send_json(423, {"status": "ERROR", "error": "KILL_SWITCH_ACTIVE"}, close=True)
                    return
                with runtime.db_lock:
                    dream = runtime.memory.consolidate_recent_tasks(max_tasks=5)
                runtime.emit_bus("ACTION_COMPLETED", "memory-dream", "Khepri-Memory-Architect", {"has_dream": bool(dream)})
                runtime.broadcast(runtime.collect_state())
                self._send_json(200, {"status": "SUCCESS", "dream": dream})
                return

            elif self.path == "/evolution/propose":
                if is_kill_switch_active(runtime.db_path):
                    self._send_json(423, {"status": "ERROR", "error": "KILL_SWITCH_ACTIVE"}, close=True)
                    return
                pid = str(data.get("proposal_id", "")).strip()[:64]
                tpath = str(data.get("target_path", "")).strip()[:200]
                rationale = str(data.get("rationale", "")).strip()[:240]
                code = data.get("candidate_code")
                if not pid or not tpath or not isinstance(code, str) or not code.strip():
                    self._send_json(400, {"status": "ERROR", "error": "INVALID_EVOLUTION_PROPOSAL"}, close=True)
                    return
                if len(code) > 8192:
                    self._send_json(413, {"status": "ERROR", "error": "CODE_TOO_LONG"}, close=True)
                    return
                try:
                    with runtime.db_lock:
                        res = runtime.evolution.evaluate_in_sandbox(
                            EvolutionProposal(proposal_id=pid, target_path=tpath, rationale=rationale or "Proposal", candidate_code=code)
                        )
                    runtime.emit_bus("APPROVAL_REQUIRED" if res["sandbox_passed"] else "ACTION_COMPLETED", pid, "SelfEvolutionEngine", {"status": res["status"]})
                    runtime.broadcast(runtime.collect_state())
                    self._send_json(200, {"status": "SUCCESS", **res})
                except PermissionError as exc:
                    runtime.emit_bus("SECURITY_ALERT", pid, "SelfEvolutionEngine", {"blocked": tpath})
                    runtime.broadcast(runtime.collect_state())
                    self._send_json(403, {"status": "ERROR", "error": str(exc)})
                return

            elif self.path == "/scheduler/select":
                if is_kill_switch_active(runtime.db_path):
                    self._send_json(423, {"status": "ERROR", "error": "KILL_SWITCH_ACTIVE"}, close=True)
                    return
                try:
                    sensitivity = int(data.get("data_sensitivity", 5))
                except (TypeError, ValueError):
                    self._send_json(400, {"status": "ERROR", "error": "INVALID_SENSITIVITY"}, close=True)
                    return
                snap = read_live_resources()
                req = ScheduleRequest("p2p-eval", required_ram_mb=1400.0, min_trust_level=5, data_sensitivity=sensitivity)
                nodes = [
                    ComputeNode("oppo_cph2811_local", True, True, 9, 75.0, snap.ram_available_mb, 0.0, False, 0.0),
                    ComputeNode("remote_peer_node", False, True, 6, 95.0, 16000.0, 35.0, True, 0.05),
                ]
                chosen = runtime.scheduler.select_node(req, nodes)
                runtime.emit_bus("ACTION_COMPLETED", "p2p-select", "P2PScheduler", {"node": chosen.node_id if chosen else "NONE", "local": bool(chosen and chosen.is_local)})
                runtime.broadcast(runtime.collect_state())
                self._send_json(
                    200,
                    {
                        "status": "SUCCESS",
                        "selected_node": chosen.node_id if chosen else None,
                        "is_local": chosen.is_local if chosen else False,
                        "data_sensitivity": sensitivity,
                    },
                )
                return

            elif self.path == "/system/backup":
                if is_kill_switch_active(runtime.db_path):
                    self._send_json(423, {"status": "ERROR", "error": "KILL_SWITCH_ACTIVE"}, close=True)
                    return
                with runtime.db_lock:
                    snap_res = create_verified_snapshot(db_path=runtime.db_path)
                runtime.emit_bus("SYSTEM_HEALTH_CHANGED", "backup", "BackupRecovery", {"integrity": snap_res["integrity"], "sha256": snap_res["sha256"][:16]})
                runtime.broadcast(runtime.collect_state())
                self._send_json(200, {"status": "SUCCESS", **snap_res})
                return

            elif self.path == "/twin/simulate":
                if is_kill_switch_active(runtime.db_path):
                    self._send_json(423, {"status": "ERROR", "error": "KILL_SWITCH_ACTIVE"}, close=True)
                    return
                scenario_name = str(data.get("scenario_name", "custom")).strip()[:80] or "custom"
                try:
                    model_ram_mb = float(data.get("model_ram_mb", 1400.0))
                    concurrent_agents = int(data.get("concurrent_agents", 4))
                except (TypeError, ValueError):
                    self._send_json(400, {"status": "ERROR", "error": "INVALID_SIMULATION_PARAMS"}, close=True)
                    return
                if model_ram_mb < 0 or concurrent_agents < 0 or concurrent_agents > 64:
                    self._send_json(400, {"status": "ERROR", "error": "SIMULATION_BOUNDS_EXCEEDED"}, close=True)
                    return
                with runtime.db_lock:
                    outcome = runtime.digital_twin.simulate(
                        SimulationScenario(
                            scenario_name=scenario_name,
                            model_ram_mb=model_ram_mb,
                            concurrent_agents=concurrent_agents,
                        )
                    )
                runtime.emit_bus("ACTION_COMPLETED", "twin-sim", "DigitalTwin", {"scenario": scenario_name, "risk": outcome.swap_risk})
                runtime.broadcast(runtime.collect_state())
                self._send_json(
                    200,
                    {
                        "status": "SUCCESS",
                        "scenario_name": outcome.scenario_name,
                        "epistemic_label": outcome.epistemic_label,
                        "projected_free_ram_mb": outcome.projected_free_ram_mb,
                        "swap_risk": outcome.swap_risk,
                        "recommended": outcome.recommended,
                        "summary": outcome.summary,
                        "disclaimer": outcome.disclaimer,
                    },
                )
                return

            elif self.path == "/code/review":
                if is_kill_switch_active(runtime.db_path):
                    self._send_json(423, {"status": "ERROR", "error": "KILL_SWITCH_ACTIVE"}, close=True)
                    return
                code = data.get("code")
                if not isinstance(code, str) or not code.strip():
                    self._send_json(400, {"status": "ERROR", "error": "CODE_REQUIRED"}, close=True)
                    return
                if len(code) > 8192:
                    self._send_json(413, {"status": "ERROR", "error": "CODE_TOO_LONG"}, close=True)
                    return
                report = runtime.coding_team.review_python_code(code)
                append_audit(
                    "THOTHCodingTeam",
                    "AST_SECURITY_REVIEW",
                    2 if report.security_ok else 5,
                    report.stage_reached,
                    db_path=runtime.db_path,
                )
                runtime.emit_bus(
                    "ACTION_COMPLETED" if report.security_ok else "SECURITY_ALERT",
                    "code-review",
                    "THOTHCodingTeam",
                    {"stage": report.stage_reached, "security_ok": report.security_ok},
                )
                runtime.broadcast(runtime.collect_state())
                self._send_json(
                    200,
                    {
                        "status": "SUCCESS",
                        "syntax_ok": report.syntax_ok,
                        "security_ok": report.security_ok,
                        "findings": report.findings,
                        "stage_reached": report.stage_reached,
                        "ready_for_founder_approval": report.ready_for_founder_approval,
                    },
                )
                return

            elif self.path == "/memory/ingest":
                title = str(data.get("title", "Untitled")).strip()
                content = str(data.get("content", "")).strip()
                provenance = str(data.get("provenance", "API-Upload")).strip()
                if not content:
                    self._send_json(400, {"status": "ERROR", "error": "CONTENT_REQUIRED"}, close=True)
                    return
                chunks_count = runtime.document_memory.ingest_document(
                    title, content, provenance=provenance
                )
                runtime.broadcast(runtime.collect_state())
                self._send_json(200, {"status": "SUCCESS", "chunks_added": chunks_count, "title": title})


            elif self.path == "/task/add":
                payload = data.get("payload")
                if not isinstance(payload, str) or not payload.strip():
                    self._send_json(400, {"status": "ERROR", "error": "PAYLOAD_REQUIRED"}, close=True)
                    return
                payload = payload.strip()
                if len(payload) > 4096:
                    self._send_json(413, {"status": "ERROR", "error": "PAYLOAD_TOO_LONG"}, close=True)
                    return
                nonce = str(data.get("nonce", "")).strip()
                signature = str(data.get("signature", "")).strip()

                with runtime.db_lock:
                    conn = get_connection(runtime.db_path)
                    try:
                        cur = conn.cursor()
                        cur.execute(
                            "INSERT INTO task_queue (agent_name, task_payload, status) VALUES ('Pending-Auction', ?, 'PENDING')",
                            (payload,),
                        )
                        task_id = cur.lastrowid
                        conn.commit()
                    finally:
                        conn.close()

                runtime.emit_bus("TASK_CREATED", f"task-{task_id}", "FounderUI", {"payload": payload[:120]})
                # Retrieve relevant memory chunks for RAG context
                mem_hits = runtime.memory_integration.search_documents(
                payload, top_k=2
            )
                augmented_payload = payload
                if mem_hits:
                    context_block = "\n".join([f"- [From: {h['title']}] {h['content']}" for h in mem_hits])
                    augmented_payload = f"Context from Memory:\n{context_block}\n\nUser Query: {payload}"

                final_status = runtime.process_task(task_id, augmented_payload, nonce=nonce, signature=signature)
                reply_text = runtime.get_task_reply(task_id)
                if reply_text:
                    with runtime.client_lock:
                        runtime._chat_history.append({"role": "user", "content": payload})
                        runtime._chat_history.append({"role": "assistant", "content": reply_text})
                        runtime._chat_history = runtime._chat_history[-20:]
                runtime.broadcast(runtime.collect_state())
                self._send_json(200, {"status": "SUCCESS", "task_id": task_id, "task_status": final_status, "reply": runtime.get_task_reply(task_id)})

            elif self.path == "/founder/approve":
                try:
                    req_id = int(data.get("request_id", 0))
                except (TypeError, ValueError):
                    self._send_json(400, {"status": "ERROR", "error": "INVALID_REQUEST_ID"})
                    return
                nonce = str(data.get("nonce", "")).strip()
                signature = str(data.get("signature", "")).strip()
                try:
                    res = runtime.approve_pending_request(req_id, nonce, signature)
                    runtime.broadcast(runtime.collect_state())
                    self._send_json(200, {"status": "SUCCESS", **res})
                except KeyError as exc:
                    self._send_json(404, {"status": "ERROR", "error": str(exc)})
                except ValueError as exc:
                    self._send_json(409, {"status": "ERROR", "error": str(exc)})
                except PermissionError as exc:
                    self._send_json(403, {"status": "ERROR", "error": str(exc)})

            elif self.path == "/founder/kill-switch":
                active = bool(data.get("active", True))
                reason = str(data.get("reason", "")).strip()
                if active:
                    runtime.control.trigger_kill_switch(reason or "Founder Kill Switch activated")
                    runtime.emit_bus("SECURITY_ALERT", "system", "FounderControl", {"kill_switch": "ACTIVE"})
                    runtime.broadcast(runtime.collect_state())
                    self._send_json(200, {"status": "SUCCESS", "kill_switch_active": True})
                else:
                    nonce = str(data.get("nonce", "")).strip()
                    signature = str(data.get("signature", "")).strip()
                    try:
                        runtime.control.release_kill_switch(nonce, signature, reason or "Founder released")
                        runtime.broadcast(runtime.collect_state())
                        self._send_json(200, {"status": "SUCCESS", "kill_switch_active": False})
                    except PermissionError as exc:
                        self._send_json(403, {"status": "ERROR", "error": str(exc)})
            else:
                self._send_json(404, {"status": "ERROR", "error": "NOT_FOUND"})

    return Handler

class ThreadedHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    allow_reuse_address = True
    daemon_threads = True

def start_server(
    host: str = "127.0.0.1",
    port: int = 8080,
    db_path: str = DEFAULT_DB_PATH,
    key_path: str = "THOTH_KHEPRI_X/security/.founder_key",
    bus_host: str = "127.0.0.1",
    bus_port: int = 9100,
):
    runtime = ThothRuntime(db_path=db_path, key_path=key_path, bus_host=bus_host, bus_port=bus_port)
    worker = threading.Thread(target=runtime.worker_loop, daemon=True)
    worker.start()
    httpd = ThreadedHTTPServer((host, port), make_handler(runtime))
    return httpd, runtime

if __name__ == "__main__":
    port = int(os.environ.get("THOTH_HTTP_PORT", "8080"))
    bus_port = int(os.environ.get("THOTH_BUS_PORT", "9100"))
    httpd, rt = start_server(port=port, bus_port=bus_port)
    actual_port = httpd.server_address[1]
    print(f"THOTH_RUNTIME_READY 127.0.0.1:{actual_port}", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        rt._stop_event.set()
        httpd.shutdown()
        httpd.server_close()