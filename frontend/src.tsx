const duoTest = !!document.querySelector('meta[name="duo-test"]');
import React, { useState, useRef, useEffect } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";
type Player = {
  avatar_url?: string;
  mute_status?: "manual" | "pending" | "applied" | "none";
  consent_local?: boolean;
  name?: string;
  connected?: boolean;
  id: string;
  word?: string;
  score: number;
  alive: boolean;
  ready: boolean;
};
type Snapshot = {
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
    personalized?: boolean;
    processed_chunks?: number;
    recognized_chunks?: number;
    quiet?: boolean;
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
  const ws = useRef<WebSocket | null>(null);
  const [account, profile] = useState<{
    avatar_url?: string;
    csrf_token: string;
    display_name: string;
  }>();
  const [busy, loading] = useState(false);
  const retries = useRef(0);
  const leaving = useRef(false);
  const generation = useRef(0);
  function retry() {
    if (local || leaving.current || retries.current >= 3) return false;
    const id = generation.current;
    E("연결 복구 중…");
    setTimeout(
      () => {
        if (id === generation.current && !leaving.current) void join(0);
      },
      1000 * 2 ** retries.current++ + Math.random() * 300,
    );
    return true;
  }
  useEffect(() => {
    if (!local) document.title = "DON’T SAY IT! · 웹 테스트";
    if (!local)
      fetch("/api/me")
        .then((r) => (r.ok ? r.json() : undefined))
        .then(profile)
        .catch(() => E("서버 연결을 확인하세요."));
  }, []);
  async function post(path: string) {
    return fetch(path, {
      method: "POST",
      headers: { "X-CSRF-Token": account?.csrf_token || "" },
    });
  }
  async function join(i: number) {
    const id = ++generation.current;
    leaving.current = false;
    loading(true);
    const r = await post(
      local ? "/demo/session/" + i : "/api/playtest/join",
    ).catch(() => null);
    if (id !== generation.current) return;
    loading(false);
    if (!r?.ok) {
      if ((!r || r.status >= 500) && retry()) return;
      if (r?.status === 401) profile(undefined);
      return E(
        r?.status === 409
          ? "정원이 찼거나 이미 게임이 시작됐습니다."
          : r?.status === 403
            ? "지정된 Discord 음성 채널에 먼저 입장하세요."
            : "접속할 수 없습니다. 다시 로그인해 주세요.",
      );
    }
    const socket = new WebSocket(
      (local ? "ws://" : "wss://") +
        location.host +
        "/ws/rooms/" +
        (await r.json()).room,
    );
    ws.current = socket;
    socket.onmessage = (e) => {
      if (ws.current !== socket) return;
      const msg = JSON.parse(e.data);
      if (msg.type === "room.snapshot") {
        retries.current = 0;
        set(msg);
      }
      if (msg.type === "demo.word" || msg.type === "word.suggest") W(msg.value);
      if (msg.type === "demo.question" || msg.type === "question.suggest")
        Q(msg.value);
      if (msg.error) E(msg.error.message);
    };
    socket.onclose = (event) => {
      if (ws.current !== socket) return;
      set(undefined);
      if (leaving.current) return;
      if (event.code === 4001)
        return E("이전 방이 종료됐습니다. 새 대기실에 입장할 수 있습니다.");
      if (retry()) return;
      E("연결이 종료됐습니다. 자리를 다시 선택하세요.");
    };
  }
  useEffect(() => {
    W(s?.me.draft || "");
    Q(s?.me.question || "");
    if (s) E("");
  }, [s?.phase, s?.round_id]);
  const draftTimer = useRef<number | undefined>(undefined);
  const saveSetup = (confirmed: boolean) => {
    window.clearTimeout(draftTimer.current);
    if (!s || s.phase !== "ROUND_PREPARING") return;
    send("word.submit", {
      word: word.trim(),
      auto: !word.trim(),
      confirmed,
      ...(s.me.id === s.host_id ? { question } : {}),
    });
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
  }, [word, question, s?.phase, s?.round_id]);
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
  if (!s && !local)
    return (
      <main className="welcome">
        <h1>
          DON’T SAY IT<span>!</span>
        </h1>
        {account ? (
          <>
            <Avatar src={account.avatar_url} name={account.display_name} />
            <p>
              {account.display_name}님, 친구들과 같은 Discord 음성 채널에 입장해
              주세요.
            </p>
            <button disabled={busy} onClick={() => join(0)}>
              대기실 입장 / 게임 복귀
            </button>
            <button
              className="logout"
              onClick={async () => {
                leaving.current = true;
                await post("/auth/logout");
                location.reload();
              }}
            >
              로그아웃
            </button>
          </>
        ) : (
          <button onClick={() => location.assign("/auth/discord/login")}>
            Discord 로그인
          </button>
        )}
        {error && <p role="alert">{error}</p>}
      </main>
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
  const blocked =
    cleaning ||
    (voiceOn &&
      (s.voice === "connecting" || !s.players.every((p) => p.consent_local)));
  const change = (patch: object) =>
    send("game.settings", { ...settings, ...patch });
  const name = (id: string) =>
    s.players.find((p) => p.id === id)?.name || names[+id] || id;
  const ranks = [...s.players].sort((a, b) => s.ranks[a.id] - s.ranks[b.id]);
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
            {s.players.length}명 · Discord 음성은 게임 PC에서만 인식해요. 원음과
            전체 문장은 저장하지 않아요. 브라우저를 닫아도 인식이 계속되고 같은
            방·모드의 재경기에도 동의가 유지돼요. 언제든 동의를 철회하거나 음성
            채널에서 나갈 수 있어요.
            {settings.mode === "survival" && (
              <strong>
                서버 소유자도 참여할 수 있어요. 탈락 시 서버 음소거에 동의해야
                합니다. 소유자 외에는 봇보다 낮은 역할이 필요해요.
              </strong>
            )}
          </p>
        )}
        {(waiting || phase === "PAUSED" || self.consent_local) && (
          <button
            className={self.consent_local ? "stop" : ""}
            onClick={() =>
              send("voice.consent", {
                consent_local: !self.consent_local,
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
      <section>
        <div className="hero">
          <div className="title">
            <div className="mode">
              {settings.mode === "score" ? "점수 경쟁" : "서바이벌"}
              {!waiting && (
                <>
                  {" "}
                  <em /> ROUND {s.ordinal} / {settings.total_rounds}
                </>
              )}
            </div>
            <h2>{labels[phase]}</h2>
          </div>
          <img className="art" src="/assets/secret.svg" alt="" />
          {!end && (
            <time className={!waiting && s.remaining <= 5 ? "urgent" : ""}>
              <Icon kind={waiting ? "users" : "time"} />
              {waiting
                ? s.players.length + " / 10"
                : Math.floor(Math.ceil(s.remaining) / 60) +
                  ":" +
                  String(Math.ceil(s.remaining) % 60).padStart(2, "0")}
            </time>
          )}
        </div>
        {s.question && (
          <h3 className="topic">
            <Icon kind="chat" />
            {s.question}
          </h3>
        )}
        {Object.keys(s.hits).length > 0 && (
          <aside className="hit-feed" aria-live="polite">
            <small>적발 기록 · {Object.keys(s.hits).length}</small>
            {Object.entries(s.hits)
              .reverse()
              .map(([id, h]) => (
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
                          (h.player === s.host_id ? s.delegate : s.host_id) &&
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
              ))}
          </aside>
        )}
        {s.warning && <p role="alert">{s.warning}</p>}
        {me.quiet && voiceOn && (
          <p role="status">
            30초 동안 발화가 집계되지 않았어요. Discord 마이크와 음성 연결을
            확인하세요.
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
                {self.ready ? (
                  <div className="setup">
                    <b>✓ 준비 완료</b>
                    <p>
                      {name(me.target!)}에게 지정한 단어 ·{" "}
                      {me.draft || "자동 지정"}
                    </p>
                    {host && <p>질문 · {me.question || "자동 선택"}</p>}
                    <button onClick={() => saveSetup(false)}>준비 취소</button>
                  </div>
                ) : (
                  <div className="setup">
                    {host && (
                      <div>
                        <h3>
                          <Icon kind="chat" />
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
                      </div>
                    )}
                    <h3>
                      <Icon kind="lock" />
                      <span>{name(me.target!)}</span>의 금칙어
                    </h3>
                    <div className="entry-row">
                      <input
                        aria-label="금칙어"
                        value={word}
                        onChange={(e) => W(e.target.value)}
                        placeholder="직접 입력 · 한글 2~10자"
                      />
                      <button
                        onClick={() =>
                          send(
                            local ? "demo.word" : "word.suggest",
                            host ? { question } : {},
                          )
                        }
                      >
                        <Icon kind="shuffle" />
                        자동 생성
                      </button>
                    </div>
                    <p>빈칸은 자동으로 채워져요.</p>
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
                  {settings.total_rounds}라운드 · 라운드당{" "}
                  {settings.round_seconds / 60}분 · 순수 대화{" "}
                  {(settings.total_rounds * settings.round_seconds) / 60}분
                </p>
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
                    </select>
                    {["total_rounds", "round_seconds"].map((k, i) => (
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
                      s.players.length < (duoTest ? 2 : 3) ||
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
                "cards " +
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
                        ? s.ranks[p.id] + "위"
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
                      {p.alive ? p.score + " 점" : "OUT"}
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
        {play && self.alive && (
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
              종료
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
        {end && s.history.length > 0 && (
          <aside>
            {(["correct", "hits", "seconds"] as const).map((key) => {
              const totals = s.players.map((p) =>
                s.history.reduce((sum, r) => sum + r[p.id][key], 0),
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
                  <span>{r.words.join(" → ")}</span>
                  <small>
                    정답 {r.correct}회 · 적발 {r.hits}회 · 발화{" "}
                    {r.seconds.toFixed(1)}초
                  </small>
                  <b>
                    {r.score}점{" "}
                    <small>
                      ({r.delta > 0 ? "+" : ""}
                      {r.delta})
                    </small>
                  </b>
                </div>
              ))}
            </div>
          ))}
        <div className="utilities">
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
                있는 단어의 등장 횟수만 PC에 저장해요. 다음 게임에도 추천과 자동
                배정에 사용하며 다른 참가자에게 후보로 나올 수 있어요. 음성과
                문장은 저장하지 않아요.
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
