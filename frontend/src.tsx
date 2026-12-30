const duoTest = !!document.querySelector('meta[name="duo-test"]');
import React, { useState, useRef, useEffect } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";
import { Center, PartyRoom, Catalog, type PartyState } from "./center";
import guide from "./rules.json";

function Rules({ mode }: { mode: string }) {
  return (
    <details className="rules-guide">
      <summary>모드별 규칙 보기</summary>
      <p>{guide.common}</p>
      {Object.entries(guide.modes).map(([id, info]) => (
        <section key={id} data-selected={mode === id}>
          <h4>
            {info.title} {mode === id && <small>현재 모드</small>}
          </h4>
          <ul>
            {info.rules.map((rule) => (
              <li key={rule}>{rule}</li>
            ))}
          </ul>
        </section>
      ))}
      <p>{guide.timed}</p>
    </details>
  );
}
type Player = {
  hits?: number;
  silence_penalty?: number;
  seconds?: number;
  eligible_seconds?: number;
  avatar_url?: string;
  mute_status?: "manual" | "pending" | "applied" | "none";
  consent_local?: boolean;
  name?: string;
  connected?: boolean;
  grace?: number;
  id: string;
  word?: string;
  score: number;
  alive: boolean;
  ready: boolean;
};
type Offer = {
  cloud?: boolean;
  game: string;
  kind: string;
  title: string;
  active: boolean;
  mode: string;
  number?: number;
  total?: number;
  count: number;
  queued: boolean;
  full: boolean;
};
type Snapshot = {
  cloud?: boolean;
  voice_busy?: boolean;
  voice_block?: string;
  previous_scores?: Record<string, { name: string; score: number }>;
  queue?: { id: string; name: string; approved: boolean }[];
  rebuilding?: boolean;
  departed?: Record<string, { name: string; score?: number; hits?: number }>;
  party?: PartyState;
  cleanup?: "manual" | "clear" | "restoring";
  warning?: string;
  voice?: "disabled" | "idle" | "connecting" | "ready" | "listening" | "failed";
  room_id: string;
  delegate?: string;
  hits: Record<string, { player: string; word: string; status: string }>;
  ranks: Record<string, number>;
  game_id: string;
  round_id: string | null;
  host_id: string;
  phase: string;
  ordinal: number;
  remaining: number;
  settings: { mode: string; total_rounds: number; round_seconds: number };
  players: Player[];
  question: string;
  me: {
    carried?: string[];
    personalized?: boolean;
    processed_chunks?: number;
    recognized_chunks?: number;
    quiet?: boolean;
    input_muted?: boolean;
    last_correct?: boolean | null;
    draft?: string;
    question?: string;
    confirmed?: boolean;
    id: string;
    target?: string;
    attempts: number;
    cooldown: number;
    version: number;
  };
  history: Record<
    string,
    {
      words: string[];
      counts?: Record<string, number>;
      score: number;
      hits: number;
      correct: number;
      delta: number;
      participated: boolean;
      seconds: number;
    }
  >[];
};
const names = ["", "보라", "망고", "민트"];
const local = location.hostname === "127.0.0.1" && location.port === "8765";
const solo = local && new URLSearchParams(location.search).has("solo");
const labels: Record<string, string> = {
  WAITING: "대기실",
  ROUND_PREPARING: "단어 준비",
  COUNTDOWN: "곧 시작합니다",
  PLAYING: "대화 중",
  PAUSED: "일시정지",
  ROUND_SETTLING: "정산 중",
  ROUND_RESULT: "라운드 결과",
  FINISHED: "최종 결과",
};
function HitBanner({ s, name }: { s: Snapshot; name: (id: string) => string }) {
  const seen = useRef(new Set(Object.keys(s.hits)));
  const [queue, update] = useState<string[]>([]);
  useEffect(() => {
    const fresh = Object.keys(s.hits).filter((id) => !seen.current.has(id));
    if (fresh.length) {
      fresh.forEach((id) => seen.current.add(id));
      update((old) => [...old, ...fresh]);
    }
  }, [s.hits]);
  const visible = queue
    .filter((id) => s.hits[id] && s.hits[id].status !== "approved")
    .slice(0, 3);
  const batch = visible.join(",");
  useEffect(() => {
    if (!batch) return;
    const timer = window.setTimeout(() => {
      const done = new Set(batch.split(","));
      update((old) => old.filter((id) => !done.has(id)));
    }, 3200);
    return () => clearTimeout(timer);
  }, [batch]);
  if (!visible.length) return null;
  return (
    <div className="hit-banner" role="status" aria-atomic="true">
      {visible.map((id) => {
        const h = s.hits[id];
        const who = name(h.player);
        return (
          <div className="hit-card" key={id}>
            <Avatar
              name={who}
              src={s.players.find((p) => p.id === h.player)?.avatar_url}
            />
            <div>
              <b>{who}</b>
              <div>“{h.word}”</div>
            </div>
            <strong>{h.status === "pending" ? "판정 대기" : "적발!"}</strong>
          </div>
        );
      })}
    </div>
  );
}
function Avatar({ src, name }: { src?: string; name: string }) {
  const [failed, setFailed] = useState("");
  return (
    <div className="avatar" aria-hidden="true">
      {src && failed !== src ? (
        <img
          alt=""
          src={src}
          referrerPolicy="no-referrer"
          onError={() => setFailed(src)}
        />
      ) : (
        Array.from(name)[0]
      )}
    </div>
  );
}
const paths = {
  time: "M9 2h6m-3 4v-4m6 6 2-2M12 10v4l3 1M21 14a9 9 0 1 1-18 0 9 9 0 1 1 18 0",
  users:
    "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M13 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M17 4a4 4 0 0 1 0 7m1 4q4 1 4 6",
  chat: "M7 18l-4 3V6q0-3 3-3h12q3 0 3 3v9q0 3-3 3H7ZM8 9h8m-8 4h5",
  lock: "M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3M12 14v3",
  shuffle:
    "M3 6h3c5 0 7 12 12 12h3m-3-3 3 3-3 3M3 18h3q2 0 4-3m4-6q2-3 4-3h3m-3-3 3 3-3 3",
  arrow: "M4 12h16m-6-6 6 6-6 6",
  settings:
    "M3 7h4m4 0h10M3 17h10m4 0h4M11 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0m6 10a2 2 0 1 1-4 0 2 2 0 1 1 4 0",
};
function Icon({ kind }: { kind: keyof typeof paths }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.9"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d={paths[kind]} />
    </svg>
  );
}
function App() {
  const [s, set] = useState<Snapshot>(),
    [word, W] = useState(""),
    [question, Q] = useState(""),
    [error, E] = useState("");
  const [revealed, reveal] = useState(0);
  const count = s?.players.length || 0;
  const showResults = s?.settings.mode === "bet" && s.phase === "FINISHED";
  useEffect(() => {
    if (!showResults) {
      reveal(0);
      return;
    }
    if (revealed >= count) return;
    const timer = setTimeout(
      () => reveal((n) => Math.min(count, n + (count - n <= 2 ? 2 : 1))),
      1100,
    );
    return () => clearTimeout(timer);
  }, [showResults, count, revealed]);
  const ws = useRef<WebSocket | null>(null);
  const [account, profile] = useState<{
    avatar_url?: string;
    csrf_token: string;
    display_name: string;
  }>();
  const [cloudOk, allowCloud] = useState(false);
  useEffect(() => allowCloud(false), [s?.game_id, s?.settings.mode]);
  const cloudCheck = (
    <label className="cloud-consent">
      <input
        type="checkbox"
        checked={cloudOk}
        onChange={(e) => allowCloud(e.target.checked)}
      />
      한국어 인식을 위해 내 Discord 음성 구간을 외부 서비스 Modal로 전송하는 데
      동의해요. 게임은 원음과 전체 대화를 저장하지 않아요.
    </label>
  );
  const [offer, offerSet] = useState<Offer>();
  const [picker, pick] = useState(false);
  const [seats, changeSeats] = useState(2);
  const [busy, loading] = useState(false);
  const retries = useRef(0);
  const leaving = useRef(false);
  const generation = useRef(0);
  function retry(game: string, resume: boolean) {
    if (local || leaving.current || retries.current >= 9) return false;
    const id = generation.current;
    E("연결 복구 중…");
    setTimeout(
      () => {
        if (id === generation.current && !leaving.current)
          void join(0, game, resume);
      },
      Math.min(10000, 1000 * 2 ** retries.current++) + Math.random() * 300,
    );
    return true;
  }
  useEffect(() => {
    if (!local) document.title = "Zasmine · 파티 게임";
    if (!local)
      fetch("/api/me")
        .then((r) => (r.ok ? r.json() : undefined))
        .then(profile)
        .catch(() => E("서버 연결을 확인하세요."));
  }, []);
  useEffect(() => {
    if (!account || local) return;
    const choice = sessionStorage.getItem("zasmine.choice");
    sessionStorage.removeItem("zasmine.choice");
    void join(0, choice || "say", !choice);
  }, [account]);
  async function post(path: string) {
    return fetch(path, {
      method: "POST",
      headers: { "X-CSRF-Token": account?.csrf_token || "" },
    });
  }
  async function join(i: number, game = "say", resume = false, ticket?: Offer) {
    const id = ++generation.current;
    leaving.current = false;
    loading(true);
    const r = await post(
      local
        ? "/demo/session/" + i
        : ticket
          ? "/api/playtest/join?queue=" +
            encodeURIComponent(ticket.game) +
            "&consent=" +
            encodeURIComponent(ticket.mode) +
            (ticket.cloud && cloudOk ? "&cloud=1" : "")
          : resume
            ? "/api/playtest/join?resume=1"
            : "/api/playtest/join?game=" + encodeURIComponent(game),
    ).catch(() => null);
    if (id !== generation.current) return;
    if (!r?.ok) {
      if ((!r || r.status >= 500 || r.status === 429) && retry(game, resume))
        return;
      const info = r ? await r.json().catch(() => null) : null;
      const reason = info?.detail;
      if (id !== generation.current) return;
      loading(false);
      if (info?.offer && (!info.offer.full || info.offer.queued)) {
        retries.current = 0;
        E("");
        if (!info.offer.queued) allowCloud(false);
        offerSet(info.offer);
        return;
      }
      offerSet(undefined);
      if (info?.offer?.full) return E("참여 대기자를 포함해 10명이 찼어요.");
      if (resume && (reason === "seat_missing" || reason === "room_missing")) {
        E(
          retries.current
            ? "이전 자리가 없어졌어요. 게임을 선택해 다시 입장하세요."
            : "",
        );
        return;
      }
      if (
        reason === "wrong_channel" &&
        resume &&
        retries.current > 0 &&
        retry(game, true)
      )
        return;
      if (r?.status === 401) profile(undefined);
      if (r?.status === 403 && reason !== "wrong_channel" && account) {
        const fresh = await fetch("/api/me")
          .then((a) => (a.ok ? a.json() : null))
          .catch(() => null);
        if (id !== generation.current) return;
        if (fresh && fresh.csrf_token !== account.csrf_token) {
          profile(fresh);
          return;
        }
      }
      const reasons: Record<string, string> = {
        removed: "방장이 이번 게임에서 내보냈어요.",
        seat_missing: "방이 바뀌었어요. 다시 입장하세요.",
        room_limit:
          "게임방 10개가 모두 사용 중이에요. 잠시 후 다시 시도하세요.",
        room_full: "대기실이 10명으로 가득 찼어요.",
        game_started:
          "진행 중인 게임에 등록된 계정이 아니에요. 처음 참여한 Discord 계정인지 확인하세요.",
        room_finished:
          "게임이 끝났어요. 방장이 새 대기실을 열면 참여할 수 있어요.",
        wrong_channel:
          "로그인할 때와 같은 Discord 음성 채널로 돌아가세요. 채널을 옮겼다면 다시 로그인하세요.",
      };
      return E(
        reasons[reason] ||
          (r?.status === 401
            ? "로그인이 만료됐어요. 다시 로그인하면 기존 자리를 확인해요."
            : "서버 연결을 확인하고 다시 시도하세요."),
      );
    }
    const { room } = await r.json();
    if (id !== generation.current) return;
    connect(
      new WebSocket(
        (local ? "ws://" : "wss://") + location.host + "/ws/rooms/" + room,
      ),
    );
  }
  function connect(socket: WebSocket) {
    ws.current = socket;
    socket.onmessage = (e) => {
      if (ws.current !== socket) return;
      const msg = JSON.parse(e.data);
      if (msg.type === "room.snapshot") {
        loading(false);
        retries.current = 0;
        offerSet(undefined);
        set(msg);
      }
      if (msg.type === "demo.word" || msg.type === "word.suggest") W(msg.value);
      if (msg.type === "demo.question" || msg.type === "question.suggest")
        Q(msg.value);
      if (msg.error) E(msg.error.message);
    };
    socket.onclose = (event) => {
      loading(false);
      if (ws.current !== socket) return;
      set(undefined);
      if (leaving.current) return;
      if (event.code === 4001)
        return E("이전 방이 종료됐습니다. 새 대기실에 입장할 수 있습니다.");
      if (retry("say", true)) return;
      E("연결이 종료됐습니다. 자리를 다시 선택하세요.");
    };
  }
  useEffect(() => {
    W(s?.me.draft || "");
    Q(s?.me.question || "");
    if (s) E("");
  }, [s?.phase, s?.round_id, s?.me.target]);
  const draftTimer = useRef<number | undefined>(undefined);
  const saveSetup = (confirmed: boolean) => {
    window.clearTimeout(draftTimer.current);
    if (!s || s.phase !== "ROUND_PREPARING") return;
    if (!s.question && s.settings.mode !== "bet") {
      if (s.me.id === s.host_id)
        send("question.submit", { text: question.trim(), confirmed });
      return;
    }
    send("word.submit", { word: word.trim(), auto: !word.trim(), confirmed });
  };
  useEffect(() => {
    if (
      s?.phase !== "ROUND_PREPARING" ||
      s.players.find((p) => p.id === s.me.id)?.ready
    )
      return;
    if ((s.me.draft || "") === word && (s.me.question || "") === question)
      return;
    if (word.trim() && !/^[가-힣]{2,10}$/.test(word.trim())) return;
    draftTimer.current = window.setTimeout(() => saveSetup(false), 350);
    return () => window.clearTimeout(draftTimer.current);
  }, [word, question, s?.phase, s?.round_id, s?.question]);
  function send(type: string, payload = {}) {
    E("");
    ws.current?.send(
      JSON.stringify({
        type,
        payload,
        command_id: crypto.randomUUID(),
        game_id: s?.game_id,
        round_id: s?.round_id,
      }),
    );
  }
  async function exitRoom() {
    leaving.current = true;
    generation.current++;
    if ((await post("/api/playtest/leave").catch(() => null))?.ok)
      location.reload();
    else {
      leaving.current = false;
      E("퇴장할 수 없어요. 연결을 확인하세요.");
    }
  }
  useEffect(() => {
    if (!offer?.queued) return;
    const timer = window.setTimeout(() => {
      if (!leaving.current) void join(0, "say", true);
    }, 3000);
    return () => window.clearTimeout(timer);
  }, [offer]);
  if (!s && offer) {
    const { kind, mode, active, number, total, queued } = offer;
    const bet = kind === "say" && mode === "bet";
    const when = !active
      ? "다음 게임"
      : bet
        ? "방장 승인 후"
        : kind === "say"
          ? "다음 라운드"
          : kind === "pronounce"
            ? "다음 차례"
            : kind === "balance" || kind === "pick"
              ? "다음 질문"
              : "다음 판";
    return (
      <main className="seat-offer">
        <small>ZASMINE · {offer.count}명 참여 중</small>
        <h1>
          {active ? "친구들이 게임 중이에요!" : "다음 게임을 준비 중이에요"}
        </h1>
        <h2>
          {offer.title}{" "}
          {kind === "say" &&
            (
              {
                bet: "내기",
                score: "점수 경쟁",
                survival: "서바이벌",
              } as Record<string, string>
            )[mode]}
        </h2>
        {!!number && (
          <p>
            {number}
            {total ? " / " + total : ""}{" "}
            {kind === "say" ? "라운드" : kind === "pronounce" ? "차례" : "문제"}
          </p>
        )}
        {queued ? (
          <>
            <strong role="status">{when} 자동으로 참여해요</strong>
            <p>이 화면과 Discord 음성 채널을 유지하세요.</p>
            <button onClick={exitRoom}>참여 취소</button>
          </>
        ) : (
          <>
            {active && (kind === "say" || kind === "pronounce") && (
              <p>
                신청하면 합류 시 봇의 {offer.cloud ? "클라우드" : "로컬"} 음성
                인식
                {mode === "survival" ? "과 탈락 시 서버 음소거" : ""}에
                동의해요.
              </p>
            )}
            {active &&
              offer.cloud &&
              (kind === "say" || kind === "pronounce") &&
              cloudCheck}
            <button
              className="primary"
              disabled={
                busy ||
                (active &&
                  offer.cloud &&
                  (kind === "say" || kind === "pronounce") &&
                  !cloudOk)
              }
              onClick={() => void join(0, kind, false, offer)}
            >
              {when}
              {bet && active ? " 참여 신청하기" : "부터 참여하기"}
            </button>
            <button onClick={() => offerSet(undefined)}>목록으로</button>
          </>
        )}
        <p role="alert">{error}</p>
      </main>
    );
  }
  if (!s && solo)
    return (
      <Center
        busy={busy}
        error={error}
        logout={() => {}}
        soloSeats={seats}
        setSeats={changeSeats}
        choose={(game) => {
          loading(true);
          E("");
          connect(
            new WebSocket(
              "ws://" + location.host + "/demo/solo/" + game + "/" + seats,
            ),
          );
        }}
      />
    );
  if (!s && !local)
    return (
      <Center
        user={account?.display_name}
        busy={busy}
        error={error}
        choose={(id) => {
          retries.current = 0;
          if (account) {
            void join(0, id || "say");
            return;
          }
          if (id) sessionStorage.setItem("zasmine.choice", id);
          location.assign("/auth/discord/login");
        }}
        logout={async () => {
          leaving.current = true;
          await post("/auth/logout");
          location.reload();
        }}
      />
    );
  if (!s)
    return (
      <main>
        <header>LOCAL PLAY</header>
        <section>
          <h1>
            DON’T SAY IT<span>!</span>
          </h1>
          <p>
            브라우저 프로필 세 개에서 서로 다른 자리를 고르세요.
            <br />첫 번째 참가자가 방장입니다.
          </p>
          {names.slice(1).map((n, i) => (
            <button key={n} onClick={() => join(i + 1)}>
              {n}
            </button>
          ))}
          <p role="alert">{error}</p>
        </section>
      </main>
    );
  const { phase, me, settings } = s,
    host = me.id === s.host_id,
    waiting = phase === "WAITING",
    prep = phase === "ROUND_PREPARING",
    play = phase === "PLAYING",
    end = phase === "FINISHED",
    self = s.players.find((p) => p.id === me.id)!;
  const voiceOn = !!s.voice && s.voice !== "disabled";
  const cleaning = s.cleanup === "manual" || s.cleanup === "restoring";
  const unavailable =
    s.voice_block ||
    (s.voice_busy
      ? "다른 방에서 음성 게임을 하고 있어요. 일반 게임은 지금 시작할 수 있어요."
      : "");
  const blocked =
    !!unavailable ||
    cleaning ||
    (voiceOn &&
      (s.voice === "connecting" || !s.players.every((p) => p.consent_local)));
  const change = (patch: object) =>
    send("game.settings", { ...settings, ...patch });
  const name = (id: string) =>
    s.players.find((p) => p.id === id)?.name ||
    s.departed?.[id]?.name ||
    names[+id] ||
    id;
  const controls = !local && (
    <section className="seat-controls">
      {s.rebuilding && (
        <p role="status">
          음성 재연결 대기 중 · 채널 복귀와 음성 동의를 확인하세요.
        </p>
      )}
      {waiting && !!Object.keys(s.previous_scores || {}).length && (
        <details>
          <summary>인원 미달로 종료된 게임 점수</summary>
          {Object.entries(s.previous_scores || {}).map(([id, p]) => (
            <div key={id}>
              {p.name} · {p.score}점
            </div>
          ))}
        </details>
      )}
      <details>
        <summary>
          참가자 {count}명{" "}
          {s.queue?.length ? " · 참여 대기 " + s.queue.length + "명" : ""}{" "}
          {s.players.some((p) => p.connected === false) && " · 복귀 대기 중"}
        </summary>
        {s.players.map((p) => (
          <div key={p.id}>
            <span>
              {name(p.id)} {p.id === s.host_id ? " · 방장" : ""}
              {p.connected === false ? " · 복귀 " + p.grace + "초" : ""}
            </span>
            {host && p.id !== me.id && (
              <>
                <button
                  disabled={p.connected === false}
                  onClick={() =>
                    confirm(name(p.id) + "님에게 방장을 넘길까요?") &&
                    send("game.transfer_host", { player_id: p.id })
                  }
                >
                  위임
                </button>
                <button
                  onClick={() =>
                    confirm(
                      name(p.id) +
                        "님을 내보낼까요? 최소 인원 미달 시 대기실로 돌아가요.",
                    ) && send("roster.kick", { player_id: p.id })
                  }
                >
                  내보내기
                </button>
              </>
            )}
          </div>
        ))}
        {s.queue?.map((p) => (
          <div key={p.id}>
            <span>
              {p.name} · {p.approved ? "승인됨" : "대기"}
            </span>
            {host && (
              <>
                {!p.approved && (
                  <button
                    onClick={() => send("roster.approve", { player_id: p.id })}
                  >
                    승인
                  </button>
                )}
                <button
                  onClick={() => send("roster.kick", { player_id: p.id })}
                >
                  거절
                </button>
              </>
            )}
          </div>
        ))}
        {!waiting && (
          <button
            onClick={() =>
              confirm("지금 나가면 자리가 바로 사라져요. 나갈까요?") &&
              exitRoom()
            }
          >
            게임 나가기
          </button>
        )}
      </details>
      {end &&
        Object.entries(s.departed || {}).map(([id, p]) => (
          <p key={id}>
            {p.name} · 이탈 {p.score !== undefined ? p.score + "점" : ""}{" "}
            {p.hits !== undefined ? p.hits + "회" : ""}
          </p>
        ))}
    </section>
  );
  if (s.party)
    return (
      <>
        {controls}
        <PartyRoom
          solo={solo}
          key={s.game_id}
          cloud={s.cloud}
          unavailable={unavailable}
          data={s.party}
          departed={s.departed}
          voice={s.voice}
          warning={s.warning}
          players={s.players.map((p) => ({ ...p, name: name(p.id) }))}
          uid={me.id}
          host={s.host_id}
          phase={phase}
          send={send}
          error={error}
          remaining={s.remaining}
          leave={async () => {
            if (local) {
              location.reload();
              return;
            }
            leaving.current = true;
            if ((await post("/api/playtest/leave")).ok) location.reload();
            else {
              leaving.current = false;
              E("퇴장할 수 없어요.");
            }
          }}
        />
      </>
    );
  const ranks = [...s.players].sort((a, b) => s.ranks[a.id] - s.ranks[b.id]);
  const bet = settings.mode === "bet";
  const discussing = prep && !bet && !s.question;
  const betTable = [
    ...ranks,
    ...Object.entries(s.departed || {}).map(([id, p]) => ({
      id,
      score: p.score ?? 100,
    })),
  ].sort((a, b) => b.score - a.score);
  const lowest = betTable.at(-1)?.score ?? 100;
  if (showResults && revealed < count && lowest < 100)
    return (
      <main className="room">
        <section className="reveal">
          <small>내기 결과 발표</small>
          <h2>오늘의 벌칙은 누구에게?</h2>
          <div aria-live="polite">
            {ranks.slice(0, revealed).map((p) => (
              <p key={p.id}>
                {name(p.id)} · {p.score}점
              </p>
            ))}
          </div>
          <button onClick={() => reveal(count)}>결과 바로 보기</button>
        </section>
      </main>
    );
  const isReady = (p: Player) =>
    p.ready &&
    p.connected !== false &&
    (!waiting || !voiceOn || p.consent_local);
  const pending = s.players.filter((p) => !isReady(p));
  const voicePanel =
    !local &&
    !end &&
    (voiceOn ? (
      <aside className="voice" data-state={s.voice}>
        {unavailable && <p role="status">{unavailable}</p>}
        <b aria-live="polite">
          {
            {
              idle: "음성 대기",
              connecting: "음성 연결 중…",
              ready: "음성 연결됨",
              listening: "한국어 음성 인식 중",
              failed: "음성 연결 실패 · 다시 시도하세요",
              disabled: "",
            }[s.voice!]
          }
        </b>
        {(waiting || phase === "PAUSED") && !self.consent_local && (
          <p>
            동의 {s.players.filter((p) => p.consent_local).length}/
            {s.players.length}명 ·{" "}
            {s.cloud
              ? "Modal에서 한국어 음성을 인식해요."
              : "Discord 음성은 게임 PC에서만 인식해요."}{" "}
            원음과 전체 문장은 저장하지 않아요. 브라우저를 닫아도 60초 동안
            인식이 계속될 수 있어요. 음성 채널을 나가면 인식이 중단되고 유예
            시간 안에 돌아오면 재개돼요. 같은 방·모드의 재경기에도 동의가
            유지돼요. 언제든 동의를 철회하거나 음성 채널에서 나갈 수 있어요.
            {settings.mode === "survival" && (
              <strong>
                탈락하면 라운드가 끝날 때까지 Discord에서 자동으로 음소거돼요.
              </strong>
            )}
          </p>
        )}
        {s.cloud &&
          !self.consent_local &&
          (waiting || phase === "PAUSED") &&
          cloudCheck}
        {(waiting || phase === "PAUSED" || self.consent_local) && (
          <button
            disabled={s.cloud && !self.consent_local && !cloudOk}
            className={self.consent_local ? "stop" : ""}
            onClick={() =>
              send("voice.consent", {
                consent_local: !self.consent_local,
                consent_cloud: !!s.cloud && cloudOk && !self.consent_local,
                ready: waiting && !self.consent_local,
                consent_mute:
                  settings.mode === "survival" && !self.consent_local,
              })
            }
          >
            {self.consent_local
              ? "음성 동의 철회"
              : settings.mode === "survival"
                ? waiting
                  ? "음성 인식·서버 음소거에 동의하고 준비"
                  : "음성 인식·서버 음소거에 동의"
                : waiting
                  ? "음성 인식에 동의하고 준비"
                  : s.cloud
                    ? "클라우드 음성 인식에 동의"
                    : "로컬 음성 인식에 동의"}
          </button>
        )}
        {waiting && self.consent_local && (
          <button onClick={() => send("player.ready", { ready: !self.ready })}>
            {self.ready ? "준비 취소" : "준비"}
          </button>
        )}
      </aside>
    ) : (
      <p>
        웹 테스트 전용 · 자동 적발과 서버 음소거가 꺼져 있습니다. 음성 플레이는
        점수 경쟁을 선택하세요.
      </p>
    ));
  return (
    <main className="room" data-phase={phase}>
      {controls}
      {solo && (
        <div className="practice">
          <button onClick={() => location.reload()}>← 체험 목록</button>가상
          플레이 · 음성 연결 없음
        </div>
      )}
      {!play && (
        <header className="brand">
          <b>
            DON’T SAY IT<span>!</span>
          </b>
          <div className="account">
            <i className={voiceOn ? "online" : ""} />
            {local ? "로컬 데모" : "Discord"}
            <Avatar src={self.avatar_url} name={name(me.id)} />
          </div>
        </header>
      )}
      <section>
        <div className="hero">
          <div className="title">
            <div className="mode">
              {bet
                ? "내기 모드"
                : settings.mode === "score"
                  ? "점수 경쟁"
                  : "서바이벌"}
              {!waiting && (
                <>
                  {" "}
                  <em /> ROUND {s.ordinal}
                  {!bet && " / " + settings.total_rounds}
                </>
              )}
            </div>
            {(!play || !s.question) && (
              <h2>{discussing ? "주제 정하기" : labels[phase]}</h2>
            )}
          </div>
          {!play && <img className="art" src="/assets/secret.svg" alt="" />}
          {!end && !discussing && (
            <time
              className={
                !waiting && !(bet && play) && s.remaining <= 5 ? "urgent" : ""
              }
            >
              <Icon kind={waiting ? "users" : "time"} />
              {waiting
                ? s.players.length + " / 10"
                : bet && (play || phase === "PAUSED")
                  ? "∞"
                  : Math.floor(Math.ceil(s.remaining) / 60) +
                    ":" +
                    String(Math.ceil(s.remaining) % 60).padStart(2, "0")}
            </time>
          )}
        </div>
        {s.question && (
          <h3 className="topic">
            {!play && <Icon kind="chat" />}
            {s.question}
          </h3>
        )}
        <HitBanner key={s.game_id + "/" + s.round_id} s={s} name={name} />
        {bet && end && (
          <aside className="bet-result">
            <small>최저점 · 벌칙 대상</small>
            <h2>
              {lowest < 100
                ? betTable
                    .filter((p) => p.score === lowest)
                    .map((p) => name(p.id))
                    .join(", ") +
                  " · " +
                  lowest +
                  "점"
                : "전원 100점 · 벌칙 없음"}
            </h2>
          </aside>
        )}
        {Object.keys(s.hits).length > 0 && !(bet && end) && (
          <aside className="hit-feed" aria-live="polite">
            <small>
              {bet ? "최근 적발" : "적발 기록"} · {Object.keys(s.hits).length}
            </small>
            {(() => {
              const rows = Object.entries(s.hits)
                .reverse()
                .map(([id, h], index) => ({
                  primary:
                    !play ||
                    index < 2 ||
                    h.status === "pending" ||
                    (h.status === "active" && h.player === me.id),
                  row: (
                    <div className="hit-row" data-status={h.status} key={id}>
                      <b>
                        {name(h.player)} · {h.word}
                      </b>{" "}
                      {
                        {
                          active: "적발",
                          pending: "판정 대기",
                          approved: "적발 취소",
                          rejected: "적발 확정",
                        }[h.status]
                      }
                      {(play || phase === "ROUND_SETTLING") && (
                        <>
                          {h.status === "active" && h.player === me.id && (
                            <button
                              onClick={() =>
                                send("violation.appeal", { violation_id: id })
                              }
                            >
                              이의 제기
                            </button>
                          )}
                          {h.status === "pending" &&
                            me.id ===
                              (h.player === s.host_id
                                ? s.delegate
                                : s.host_id) &&
                            [true, false].map((approved) => (
                              <button
                                key={String(approved)}
                                onClick={() =>
                                  send("violation.resolve", {
                                    violation_id: id,
                                    approved,
                                  })
                                }
                              >
                                {approved ? "승인" : "거절"}
                              </button>
                            ))}
                        </>
                      )}
                    </div>
                  ),
                }));
              const older = rows.filter((r) => !r.primary);
              return (
                <>
                  {rows.filter((r) => r.primary).map((r) => r.row)}
                  {older.length > 0 && (
                    <details>
                      <summary>이전 기록 {older.length}건</summary>
                      {older.map((r) => r.row)}
                    </details>
                  )}
                </>
              );
            })()}
          </aside>
        )}
        {s.warning && <p role="alert">{s.warning}</p>}
        {bet && me.input_muted && (
          <p role="status">
            Discord 마이크가 음소거됐어요. 지금은 금칙어를 인식할 수 없고,
            음소거 시간은 발화 기준에서 제외돼요.
          </p>
        )}
        {me.quiet && voiceOn && (
          <p role="status">
            {bet ? "3분" : "30초"} 동안 발화가 집계되지 않았어요. Discord
            마이크와 음성 연결을 확인하세요.
          </p>
        )}
        {cleaning && (
          <p role="alert">
            {s.cleanup === "manual"
              ? "음소거 복구가 확인되지 않았습니다. 서버 관리자가 해당 참가자의 상태를 확인해 주세요."
              : "연결 종료 및 음소거 복구 확인 중…"}
          </p>
        )}
        <div className={waiting || prep ? "layout" : "board"}>
          <div className="stage">
            {prep && (
              <>
                {discussing ? (
                  <div className="setup">
                    {host ? (
                      <>
                        <h3>
                          {!play && <Icon kind="chat" />}
                          이번 라운드 질문
                        </h3>
                        <div className="entry-row">
                          <input
                            aria-label="질문"
                            maxLength={200}
                            value={question}
                            onChange={(e) => Q(e.target.value)}
                            placeholder="비워두면 자동 선택"
                          />
                          <button
                            onClick={() =>
                              send(local ? "demo.question" : "question.suggest")
                            }
                          >
                            <Icon kind="shuffle" />
                            질문 추천
                          </button>
                        </div>

                        <button
                          className="quick"
                          onClick={() => saveSetup(true)}
                        >
                          {question.trim() ? "질문 공개" : "랜덤 질문으로 시작"}
                        </button>
                      </>
                    ) : (
                      <h3>다 같이 주제를 정해 주세요</h3>
                    )}
                    <p>
                      디스코드에서 함께 상의하세요. 시간 제한은 없어요. 방장이
                      질문을 공개하면 60초 동안 금칙어를 정해요.
                    </p>
                  </div>
                ) : self.ready ? (
                  <div className="setup">
                    <b>✓ 준비 완료</b>
                    <p>
                      {name(me.target!)}에게 지정한 단어 ·{" "}
                      {me.draft || "자동 지정"}
                    </p>

                    <button onClick={() => saveSetup(false)}>준비 취소</button>
                  </div>
                ) : (
                  <div className="setup">
                    <h3>
                      <Icon kind="lock" />
                      <span>{name(me.target!)}</span>의 금칙어
                    </h3>
                    {!!me.carried?.length && (
                      <p>
                        유지할 단어 · {me.carried.join(" · ")}
                        <br />새 금칙어 하나를 추가하세요.
                      </p>
                    )}
                    <div className="entry-row">
                      <input
                        aria-label="금칙어"
                        value={word}
                        onChange={(e) => W(e.target.value)}
                        placeholder="직접 입력 · 한글 2~10자"
                      />
                      <button
                        onClick={() =>
                          send(local ? "demo.word" : "word.suggest", {})
                        }
                      >
                        <Icon kind="shuffle" />
                        자동 생성
                      </button>
                    </div>
                    <p>
                      모두 준비하면 바로 시작해요. 시간이 끝나면 빈칸은 자동으로
                      채워져요.
                    </p>
                    <button className="quick" onClick={() => saveSetup(true)}>
                      준비
                      <Icon kind="arrow" />
                    </button>
                  </div>
                )}
              </>
            )}
            {waiting && (
              <div className="lobby">
                <h3>
                  <Icon kind="settings" />
                  게임 설정
                </h3>
                <p>
                  {
                    guide.modes[settings.mode as keyof typeof guide.modes]
                      ?.summary
                  }
                  {!bet && (
                    <>
                      <br />
                      {settings.total_rounds}라운드 · 라운드당{" "}
                      {settings.round_seconds / 60}분 · 순수 대화{" "}
                      {(settings.total_rounds * settings.round_seconds) / 60}분
                    </>
                  )}
                </p>
                <Rules mode={settings.mode} />
                {!local && (
                  <>
                    <button
                      onClick={() =>
                        navigator.clipboard
                          .writeText(location.origin)
                          .then(() => E("초대 링크를 복사했습니다."))
                          .catch(() => E(location.origin))
                      }
                    >
                      초대 링크 복사
                    </button>
                    <button
                      onClick={async () => {
                        leaving.current = true;
                        if ((await post("/api/playtest/leave")).ok)
                          location.reload();
                        else leaving.current = false;
                      }}
                    >
                      퇴장
                    </button>
                  </>
                )}
                {host && (
                  <div className="selects">
                    <select
                      aria-label="모드"
                      value={settings.mode}
                      onChange={(e) => change({ mode: e.target.value })}
                    >
                      <option value="survival">서바이벌</option>
                      <option value="score">점수 경쟁</option>
                      <option value="bet">내기 모드</option>
                    </select>
                    {!bet &&
                      ["total_rounds", "round_seconds"].map((k, i) => (
                        <select
                          key={k}
                          aria-label={i ? "시간" : "라운드"}
                          value={
                            i ? settings.round_seconds : settings.total_rounds
                          }
                          onChange={(e) => change({ [k]: +e.target.value })}
                        >
                          {Array.from({ length: 10 }, (_, j) => (
                            <option key={j} value={(j + 1) * (i ? 60 : 1)}>
                              {j + 1}
                              {i ? "분" : "라운드"}
                            </option>
                          ))}
                        </select>
                      ))}
                  </div>
                )}
                {voicePanel}
                {!voiceOn && (
                  <button
                    onClick={() => send("player.ready", { ready: !self.ready })}
                  >
                    {self.ready ? "준비 취소" : "준비"}
                  </button>
                )}
                {host && (
                  <button
                    className="quick"
                    disabled={
                      blocked ||
                      s.players.length < (duoTest || solo ? 2 : 3) ||
                      !s.players.every((p) => p.ready && p.connected !== false)
                    }
                    onClick={() => send("game.start")}
                  >
                    시작
                  </button>
                )}
              </div>
            )}
          </div>
          <div className={waiting || prep ? "roster" : "table"}>
            {(waiting || prep) && (
              <div className="ready-summary" role="status">
                <b>
                  준비 {s.players.length - pending.length}/{s.players.length}
                </b>
                <progress
                  value={s.players.length - pending.length}
                  max={s.players.length}
                />{" "}
                <span>
                  {pending.length
                    ? "대기 중 · " + pending.map((p) => name(p.id)).join(", ")
                    : "모두 준비됐어요"}
                </span>
              </div>
            )}
            <div
              className={
                bet && !waiting && !prep
                  ? "cards bet-cards"
                  : "cards " +
                    (play || phase === "COUNTDOWN"
                      ? s.players.length <= 4
                        ? "compact"
                        : "orbit"
                      : "")
              }
            >
              {(end ? ranks : s.players).map((p, i) => (
                <article
                  data-ready={
                    waiting || prep ? (isReady(p) ? "yes" : "no") : undefined
                  }
                  style={
                    {
                      "--angle": (360 * i) / s.players.length + "deg",
                    } as React.CSSProperties
                  }
                  className={
                    p.id === me.id ? "mine" : p.id === me.target ? "target" : ""
                  }
                  key={p.id}
                >
                  <Avatar src={p.avatar_url} name={name(p.id)} />
                  <div className="player-name">
                    {p.connected === false && <small>연결 끊김 </small>}
                    {p.id === s.host_id ? <span title="방장">♛ </span> : null}
                    {name(p.id)} {p.id === me.id ? <small>나</small> : null}
                  </div>
                  <strong>
                    {waiting || prep
                      ? isReady(p)
                        ? "✓ 준비 완료"
                        : waiting && voiceOn && !p.consent_local
                          ? "동의 대기"
                          : "대기 중"
                      : end
                        ? bet
                          ? s.ranks[p.id] + "위 · " + p.score + "점"
                          : s.ranks[p.id] + "위"
                        : phase === "ROUND_RESULT"
                          ? settings.mode === "score"
                            ? "라운드 종료"
                            : p.alive
                              ? "생존"
                              : "탈락"
                          : p.word || "???"}
                  </strong>
                  {!waiting && !prep && (
                    <div className="points">
                      {bet ? (
                        end ? (
                          <>
                            적발 {p.hits}회 · 발화 부족{" "}
                            {-(p.silence_penalty ?? 0)}점
                            <br />
                            <small>
                              발화 {p.seconds?.toFixed(1)}초 / 기준 시간{" "}
                              {Math.floor((p.eligible_seconds || 0) / 60)}분{" "}
                              {Math.floor((p.eligible_seconds || 0) % 60)}초
                            </small>
                          </>
                        ) : (
                          "비공개"
                        )
                      ) : p.alive ? (
                        p.score + " 점"
                      ) : (
                        "OUT"
                      )}
                    </div>
                  )}
                  {p.mute_status && p.mute_status !== "none" && (
                    <div>
                      {
                        {
                          applied: "서버 음소거",
                          pending: "변경 중",
                          manual: "관리자 확인 필요",
                        }[p.mute_status]
                      }
                    </div>
                  )}
                </article>
              ))}
            </div>
          </div>
        </div>
        {play && !bet && self.alive && (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              send("word.guess", {
                guess: word,
                expected_word_version: me.version,
              });
              W("");
            }}
          >
            <input
              aria-label="추리"
              value={word}
              onChange={(e) => W(e.target.value)}
              placeholder="내 금칙어는?"
            />
            <button disabled={!me.attempts || me.cooldown > 0}>
              추리 ({me.attempts})
            </button>
            <p role="status">
              {me.last_correct == null
                ? ""
                : me.last_correct
                  ? "정답! 새 단어가 배정됐어요."
                  : "오답입니다."}{" "}
              {me.cooldown > 0 &&
                me.attempts > 0 &&
                Math.ceil(me.cooldown) + "초 후 다시 추리할 수 있어요."}
            </p>
          </form>
        )}
        <div className="controls">
          {bet && play && host && (
            <>
              <button
                onClick={() => send("game.next_round", { action: "replace" })}
              >
                다음 라운드 · 교체
              </button>
              <button
                onClick={() =>
                  send("game.next_round", { action: "accumulate" })
                }
              >
                다음 라운드 · 누적
              </button>
            </>
          )}
          {host &&
            (waiting || play || phase === "PAUSED" || end) &&
            !solo &&
            s.players.length > 1 && (
              <select
                aria-label="방장 넘기기"
                value=""
                disabled={s.voice === "connecting"}
                onChange={(e) => {
                  const id = e.currentTarget.value;
                  if (
                    id &&
                    confirm(
                      name(id) +
                        "님에게 방장을 넘길까요? 게임 관리 권한이 이전됩니다.",
                    )
                  )
                    send("game.transfer_host", { player_id: id });
                }}
              >
                <option value="" disabled>
                  방장 넘기기
                </option>
                {s.players
                  .filter((p) => p.id !== me.id && p.connected !== false)
                  .map((p) => (
                    <option key={p.id} value={p.id}>
                      {name(p.id)}
                    </option>
                  ))}
              </select>
            )}
          {host && (play || phase === "PAUSED") && (
            <button
              disabled={!play && blocked}
              onClick={() => send(play ? "game.pause" : "game.resume")}
            >
              {play ? "일시정지" : "재개"}
            </button>
          )}
          {host && !end && !waiting && (
            <button className="stop" onClick={() => send("game.stop")}>
              {bet ? "종료 및 집계" : "종료"}
            </button>
          )}
        </div>
        {host && end && (
          <>
            <button disabled={cleaning} onClick={() => send("game.rematch")}>
              재경기
            </button>
            {!local && (
              <button
                disabled={busy || cleaning}
                className="stop"
                onClick={async () => {
                  if (
                    !confirm(
                      "기존 방을 닫고 기본 설정으로 새 방을 만들까요? 다른 참가자는 다시 입장해야 합니다.",
                    )
                  )
                    return;
                  leaving.current = true;
                  loading(true);
                  const response = await post(
                    "/api/playtest/" + s.room_id + "/new/" + s.game_id,
                  ).catch(() => null);
                  leaving.current = false;
                  loading(false);
                  if (response?.ok) {
                    ws.current = null;
                    set(undefined);
                    await join(0);
                  } else
                    E(
                      "새 방을 만들 수 없습니다. 채널 연결과 방 상태를 확인하세요.",
                    );
                }}
              >
                새 방 만들기
              </button>
            )}
          </>
        )}
        {end && !bet && s.history.length > 0 && (
          <aside>
            {(["correct", "hits", "seconds"] as const).map((key) => {
              const totals = s.players.map((p) =>
                s.history.reduce((sum, r) => sum + (r[p.id]?.[key] ?? 0), 0),
              );
              const best = Math.max(...totals);
              return (
                best > 0 && (
                  <p key={key}>
                    <small>
                      {
                        {
                          correct: "명탐정",
                          hits: "최다 적발",
                          seconds: "최다 발화",
                        }[key]
                      }
                    </small>
                    {s.players
                      .filter((p, i) => totals[i] === best)
                      .map((p) => name(p.id))
                      .join(", ")}
                  </p>
                )
              );
            })}
          </aside>
        )}
        {(end || phase === "ROUND_RESULT") &&
          s.history.map((h, i) => (
            <div key={i} className="history">
              <h3>ROUND {i + 1}</h3>
              {Object.entries(h).map(([id, r]) => (
                <div className="record" key={id}>
                  <b>{name(id)}</b>
                  <span>
                    {bet
                      ? r.words
                          .map((w) => w + " " + (r.counts?.[w] ?? 0) + "회")
                          .join(" · ")
                      : r.words.join(" → ")}
                  </span>
                  <small>
                    {bet ? (
                      "이번 라운드 " + r.hits + "회"
                    ) : (
                      <>
                        정답 {r.correct}회 · 적발 {r.hits}회 · 발화{" "}
                        {r.seconds.toFixed(1)}초
                      </>
                    )}
                  </small>
                  <b>
                    {bet ? (
                      "라운드 후 " + r.score + "점"
                    ) : (
                      <>
                        {r.score}점{" "}
                        <small>
                          ({r.delta > 0 ? "+" : ""}
                          {r.delta})
                        </small>
                      </>
                    )}
                  </b>
                </div>
              ))}
            </div>
          ))}
        {host && (waiting || end) && (
          <>
            <button disabled={cleaning} onClick={() => pick(!picker)}>
              다른 게임 선택
            </button>
            {picker && (
              <Catalog
                disabled={cleaning}
                choose={(kind) => {
                  pick(false);
                  if (kind !== "say") send("game.select", { kind });
                }}
              />
            )}
          </>
        )}
        {solo && play && (
          <div className="practice">
            {s.players
              .filter((p) => p.alive)
              .map((p) => (
                <button
                  key={p.id}
                  onClick={() => send("demo.hit", { player_id: p.id })}
                >
                  {p.id === me.id ? "나" : name(p.id)} 적발 체험
                </button>
              ))}
          </div>
        )}
        <div className="utilities">
          {!waiting && <Rules mode={settings.mode} />}
          {voiceOn && play && (
            <details className="privacy">
              <summary>음성 인식 상태</summary>
              <p>
                내 음성 처리 {me.processed_chunks ?? 0}구간 · 문자가 인식된 구간{" "}
                {me.recognized_chunks ?? 0}개
              </p>
            </details>
          )}
          {!waiting && voicePanel}
          {me.personalized !== undefined && (waiting || me.personalized) && (
            <details className="privacy">
              <summary>
                개인화 설정 · {me.personalized ? "켜짐" : "꺼짐"}
              </summary>
              <p>
                선택 사항이에요. 동의하면 이 서버에서 Discord 계정별로 목록에
                있는 단어의 등장 횟수만 게임 서버에 저장해요. 다음 게임에도
                추천과 자동 배정에 사용하며 다른 참가자에게 후보로 나올 수
                있어요. 음성과 문장은 저장하지 않아요.
              </p>
              <button
                onClick={() =>
                  send("habit.preference", { enabled: !me.personalized })
                }
              >
                {me.personalized
                  ? "동의 철회 및 내 기록 삭제"
                  : "개인화 저장 및 추천에 동의"}
              </button>
            </details>
          )}
        </div>
        <p role="alert">{error}</p>
      </section>
    </main>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
