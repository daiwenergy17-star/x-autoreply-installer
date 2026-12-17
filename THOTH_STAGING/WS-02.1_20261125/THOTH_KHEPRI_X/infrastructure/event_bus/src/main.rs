use std::collections::VecDeque;
use std::env;
use std::io::{BufRead, BufReader, Write};
use std::net::{TcpListener, TcpStream};
use std::sync::{Arc, Mutex};
use std::thread;
use std::time::{Instant, SystemTime, UNIX_EPOCH};

const MAX_HISTORY: usize = 500;

const VALID_EVENT_TYPES: &[&str] = &[
    "TASK_CREATED",
    "TASK_PLANNED",
    "AGENT_ASSIGNED",
    "MODEL_SELECTED",
    "EVIDENCE_COLLECTED",
    "VERIFICATION_REQUESTED",
    "APPROVAL_REQUIRED",
    "ACTION_AUTHORIZED",
    "ACTION_COMPLETED",
    "DEPLOYMENT_REQUESTED",
    "DEPLOYMENT_APPROVED",
    "ROLLBACK_REQUESTED",
    "SECURITY_ALERT",
    "SYSTEM_HEALTH_CHANGED",
];

#[derive(Clone)]
struct EventRecord {
    seq: u64,
    ts_ms: u128,
    event_type: String,
    task_id: String,
    actor: String,
    payload: String,
}

impl EventRecord {
    fn to_wire_line(&self) -> String {
        format!(
            "EVENT {} {} {} {} {} {}\n",
            self.seq, self.ts_ms, self.event_type, self.task_id, self.actor, self.payload
        )
    }
}

struct BusState {
    next_seq: u64,
    started_at: Instant,
    history: VecDeque<EventRecord>,
    subscribers: Vec<TcpStream>,
}

impl BusState {
    fn new() -> Self {
        Self {
            next_seq: 1,
            started_at: Instant::now(),
            history: VecDeque::with_capacity(MAX_HISTORY),
            subscribers: Vec::new(),
        }
    }

    fn publish(
        &mut self,
        event_type: &str,
        task_id: &str,
        actor: &str,
        payload: &str,
    ) -> u64 {
        let seq = self.next_seq;
        self.next_seq += 1;
        let ts_ms = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map(|d| d.as_millis())
            .unwrap_or(0);

        let record = EventRecord {
            seq,
            ts_ms,
            event_type: event_type.to_string(),
            task_id: task_id.to_string(),
            actor: actor.to_string(),
            payload: payload.to_string(),
        };
        let wire = record.to_wire_line();

        if self.history.len() >= MAX_HISTORY {
            self.history.pop_front();
        }
        self.history.push_back(record);

        let mut alive = Vec::with_capacity(self.subscribers.len());
        for mut sub in self.subscribers.drain(..) {
            if sub.write_all(wire.as_bytes()).is_ok() && sub.flush().is_ok() {
                alive.push(sub);
            }
        }
        self.subscribers = alive;
        seq
    }
}

fn is_valid_token(s: &str) -> bool {
    !s.is_empty() && s.len() <= 128 && !s.chars().any(|c| c.is_whitespace() || c.is_control())
}

fn handle_client(stream: TcpStream, state: Arc<Mutex<BusState>>) {
    let reader_stream = match stream.try_clone() {
        Ok(s) => s,
        Err(_) => return,
    };
    let mut writer = stream;
    let mut reader = BufReader::new(reader_stream);
    let mut line = String::new();

    loop {
        line.clear();
        match reader.read_line(&mut line) {
            Ok(0) | Err(_) => break,
            Ok(_) => {}
        }
        let trimmed = line.trim_end_matches(&['\r', '\n'][..]);
        if trimmed.is_empty() {
            continue;
        }

        if trimmed == "PING" {
            let resp = {
                let guard = state.lock().unwrap();
                format!(
                    "PONG {} {} {}\n",
                    guard.started_at.elapsed().as_secs(),
                    guard.next_seq.saturating_sub(1),
                    guard.subscribers.len()
                )
            };
            if writer.write_all(resp.as_bytes()).is_err() || writer.flush().is_err() {
                break;
            }
        } else if trimmed == "SUB" {
            if let Ok(sub_clone) = writer.try_clone() {
                let mut guard = state.lock().unwrap();
                if writer.write_all(b"SUBSCRIBED\n").is_err() || writer.flush().is_err() {
                    break;
                }
                guard.subscribers.push(sub_clone);
            }
        } else if let Some(rest) = trimmed.strip_prefix("HISTORY") {
            let limit: usize = rest.trim().parse().unwrap_or(20).min(MAX_HISTORY);
            let lines: Vec<String> = {
                let guard = state.lock().unwrap();
                let start = guard.history.len().saturating_sub(limit);
                guard.history.iter().skip(start).map(|e| e.to_wire_line()).collect()
            };
            let mut failed = false;
            for l in lines {
                if writer.write_all(l.as_bytes()).is_err() {
                    failed = true;
                    break;
                }
            }
            if failed || writer.write_all(b"END\n").is_err() || writer.flush().is_err() {
                break;
            }
        } else if let Some(rest) = trimmed.strip_prefix("PUB ") {
            let parts: Vec<&str> = rest.splitn(4, ' ').collect();
            if parts.len() < 4 {
                let _ = writer.write_all(b"ERR INVALID_PUB_FORMAT\n");
                let _ = writer.flush();
                continue;
            }
            let (event_type, task_id, actor, payload) = (parts[0], parts[1], parts[2], parts[3].trim());
            if !VALID_EVENT_TYPES.contains(&event_type) {
                let _ = writer.write_all(b"ERR INVALID_EVENT_TYPE\n");
                let _ = writer.flush();
                continue;
            }
            if !is_valid_token(task_id) || !is_valid_token(actor) || payload.is_empty() {
                let _ = writer.write_all(b"ERR INVALID_EVENT_FIELDS\n");
                let _ = writer.flush();
                continue;
            }
            let seq = {
                let mut guard = state.lock().unwrap();
                guard.publish(event_type, task_id, actor, payload)
            };
            let ok_line = format!("OK {}\n", seq);
            if writer.write_all(ok_line.as_bytes()).is_err() || writer.flush().is_err() {
                break;
            }
        } else {
            if writer.write_all(b"ERR UNKNOWN_COMMAND\n").is_err() || writer.flush().is_err() {
                break;
            }
        }
    }
}

fn main() {
    let bind_addr = env::var("THOTH_BUS_ADDR").unwrap_or_else(|_| "127.0.0.1:9100".to_string());
    let listener = TcpListener::bind(&bind_addr).expect("Failed to bind THOTH Rust Event Bus");
    let local_addr = listener.local_addr().expect("Failed to read local_addr");
    println!("THOTH_RUST_BUS_READY {}", local_addr);
    let _ = std::io::stdout().flush();

    let state = Arc::new(Mutex::new(BusState::new()));
    for stream in listener.incoming() {
        if let Ok(stream) = stream {
            let st = Arc::clone(&state);
            thread::spawn(move || handle_client(stream, st));
        }
    }
}
