import React, { useState } from "react";
import "./center.css";

const catalog = [
  [
    "say",
    "금칙어 게임",
    "내 단어는 비밀! 친구의 금칙어를 유도하세요.",
    "#c0a6ff",
    "M5 4h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2h-8l-5 4v-4H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2 M8 9l8 4m-8 0 8-4",
  ],
  [
    "pronounce",
    "발음 게임",
    "왼쪽? 오른쪽? 늘어나는 카드를 한 번에 읽어요.",
    "#67e8ce",
    "M9 3h6v10a3 3 0 0 1-6 0z M5 11v2a7 7 0 0 0 14 0v-2 M12 20v2",
  ],
  [
    "liar",
    "라이어 게임",
    "일반 라이어와 바보라이어. 다른 한 명을 찾아요.",
    "#ff9aaf",
    "M3 5q9 4 18 0v7q-2 10-9 6Q5 22 3 12z M6 11l3 1m6 0 3-1",
  ],
  [
    "pick",
    "지목 게임",
    "우리 중 가장 그럴 것 같은 친구는?",
    "#ffca70",
    "M8 11V4a2 2 0 0 1 4 0v6l6 1q3 0 2 5l-2 6H9l-6-8q-1-4 5 0z",
  ],
  [
    "balance",
    "밸런스 게임",
    "선택은 딱 하나. 친구들과 취향을 비교해요.",
    "#74dcda",
    "M12 3v17m-5 1h10M3 7l18-2M6 7l-4 8q4 4 8 0L6 7m12-1-4 8q4 4 8 0z",
  ],
  [
    "teams",
    "팀 만들기",
    "인원 차이가 한 명 이내로 나눠요.",
    "#90baff",
    "M8 4a3 3 0 1 0 .1 0M16 4a3 3 0 1 0 .1 0M2 20v-3a6 6 0 0 1 12 0v3zm13-9q7 0 7 6v3h-5",
  ],
  [
    "ladder",
    "사다리타기",
    "각자 어떤 결과에 도착할까요?",
    "#99e1ad",
    "M4 3v18M12 3v18M20 3v18M4 6h8m0 5h8M4 15h8m0 3h8",
  ],
  [
    "wheel",
    "행운의 룰렛",
    "오늘의 주인공 한 명을 뽑아요.",
    "#ffac7b",
    "M12 2a10 10 0 1 0 .1 0M12 2v20M2 12h20M5 5l14 14M5 19 19 5",
  ],
] as const;
export type Person = {
  id: string;
  name?: string;
  avatar_url?: string;
  connected?: boolean;
  ready?: boolean;
  consent_local?: boolean;
  score: number;
};
type Poll = {
  topic: string;
  options?: string[];
  counts: Record<string, number>;
};
export type PartyState = {
  draw_ids?: string[];
  stage?: "waiting" | "draw" | "place" | "retry" | "read" | "done";
  cards?: string[];
  side?: "left" | "right" | "middle" | null;
  pending?: string | null;
  position?: number | null;
  reader?: string;
  progress?: number;
  last?: {
    player: string;
    passed: boolean;
    length: number;
    card?: number;
    reason?: "repeat" | "pause" | "mismatch" | "incomplete";
  };
  categories?: string[];
  variant?: "classic" | "blind";
  odd_word?: string;
  total?: number;
  results?: Poll[];
  prompt?: string;
  picture?: boolean;
  number?: number;
  missed?: boolean;
  answer?: string;
  solved?: string;
  kind: string;
  role?: string;
  word?: string;
  topic?: string;
  options?: string[];
  votes: number;
  voted: boolean;
  counts?: Record<string, number>;
  winner?: string;
  teams?: string[][];
  liar?: string;
  caught?: boolean;
  guessing?: boolean;
  guess_result?: "correct" | "wrong" | "timeout" | "escaped";
  cancelled?: boolean;
  bottom?: number[];
  steps?: number[];
  labels?: string[];
};
const title = (k: string) => catalog.find((c) => c[0] === k)?.[1];
export function Catalog({
  choose,
  disabled = false,
}: {
  choose: (id: string) => void;
  disabled?: boolean;
}) {
  return (
    <div className="catalog">
      {catalog.map(([id, name, desc, color, path]) => (
        <button
          key={id}
          disabled={disabled}
          style={{ "--accent": color } as React.CSSProperties}
          onClick={() => choose(id)}
        >
          <svg
            aria-hidden="true"
            viewBox="0 0 24 24"
            stroke="currentColor"
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth="1.7"
            fill="none"
          >
            <path d={path} />
          </svg>
          <b>{name}</b>
          <span>{desc}</span>
          <i>↗</i>
        </button>
      ))}
    </div>
  );
}

export function Center({
  soloSeats,
  setSeats,
  user,
  choose,
  logout,
  busy,
  error,
}: {
  user?: string;
  soloSeats?: number;
  setSeats?: (n: number) => void;
  choose: (id: string) => void;
  logout: () => void;
  busy: boolean;
  error: string;
}) {
  return (
    <main className="center">
      <header>
        <b>
          ZASMINE<span>✦</span>
        </b>
        {soloSeats ? (
          <span>혼자 체험하기</span>
        ) : user ? (
          <button onClick={logout}>{user} · 로그아웃</button>
        ) : (
          <button onClick={() => choose("")}>Discord 로그인</button>
        )}
      </header>
      <div className="center-hero">
        <div>
          <small>DISCORD PARTY GAMES</small>
          <h1>오늘은 뭐 하고 놀까?</h1>
          <p>
            {soloSeats
              ? "가상 친구가 준비와 투표를 알아서 해요. 게임을 고르면 바로 방장이 됩니다."
              : "친구들과 같은 Discord 음성 채널에 모여 게임을 골라보세요."}
          </p>
        </div>
        <img alt="" src="/assets/secret.svg" />
      </div>
      {soloSeats && (
        <div className="practice">
          <label>
            가상 참가자 수{" "}
            <select
              value={soloSeats - 1}
              onChange={(e) => setSeats?.(1 + Number(e.target.value))}
            >
              {Array.from({ length: 9 }, (_, i) => (
                <option key={i} value={i + 1}>
                  {i + 1}명 · 나 포함 {i + 2}명
                </option>
              ))}
            </select>
          </label>
          <span>라이어 게임은 최소 3명으로 맞춰져요.</span>
        </div>
      )}
      {error && <p role="alert">{error}</p>}
      {busy && <p role="status">대기실에 연결하고 있어요…</p>}
      <Catalog choose={choose} disabled={busy} />
      {soloSeats ? (
        <footer>
          이 PC에서만 실행되는 체험방이에요. 실제 Discord 연결이나 음성 인식
          없이 진행하며, 새로고침하면 처음으로 돌아가요.
        </footer>
      ) : (
        <footer>
          먼저 입장한 사람이 방장이 돼요. 이미 방이 열려 있으면 그 방에
          합류해요.
          <br />
          금칙어 게임에서 동의한 경우에만 봇이 음성을 인식합니다.
        </footer>
      )}
    </main>
  );
}

const rules: Record<string, string> = {
  quiz: "그림은 단어를, 대사는 말한 사람이나 사물을 맞혀요. 문제당 15초, 먼저 맞힌 한 명에게 1점! 10문제 후 최고 점수가 이겨요.",
  pronounce:
    "무작위로 한 장 뽑아 양끝이나 카드 사이에 붙이고 왼쪽부터 전부 읽어요. 첫 장은 바로 읽어요. ‘원리’를 ‘월리’로 읽어도 돼요. 소리를 반복하거나 길게 멈추거나 다르게 읽으면 벌점 1점과 함께 카드가 초기화돼요. 카드 안에서는 1.5초, 카드 사이에서는 3초 이상 멈추면 걸려요. 성공하면 다음 사람이 한 장 더 붙여요. 방장이 종료하면 벌점이 가장 적은 사람이 이겨요.",
  liar: "라이어는 주제만, 시민은 같은 제시어를 받아요. 한 명씩 한 문장으로 힌트를 말한 뒤 라이어를 지목하세요. 동률이면 라이어가 이겨요. 잡힌 라이어도 30초 안에 시민 제시어를 한 번에 맞히면 역전해요.",
  pick: "질문에 가장 잘 어울리는 한 명을 익명으로 지목하세요. 자기 자신도 선택할 수 있어요.",
  balance: "둘 중 하나를 익명으로 선택하세요. 모두 투표하면 결과가 공개돼요.",
  teams: "방에 들어온 사람을 무작위로 섞어 고르게 팀을 나눠요.",
  ladder:
    "방장이 도착 칸을 정하면 참가자마다 다른 경로를 따라 결과가 정해져요. 빈칸은 첫 칸 당첨, 나머지 통과예요.",
  wheel: "참가자 중 한 명을 같은 확률로 추첨해요.",
};
type Props = {
  cloud?: boolean;
  unavailable?: string;
  departed?: Record<string, { name: string }>;
  solo?: boolean;
  voice?: string;
  warning?: string;
  data: PartyState;
  players: Person[];
  uid: string;
  host: string;
  phase: string;
  send: (kind: string, p?: object) => void;
  leave: () => void;
  error: string;
  remaining: number;
};
export function PartyRoom({
  cloud,
  unavailable,
  departed,
  solo,
  data: d,
  voice,
  warning,
  players,
  uid,
  host,
  phase,
  send,
  leave,
  error,
  remaining,
}: Props) {
  const [variant, setVariant] = useState("classic"),
    [category, setCategory] = useState("랜덤"),
    [rounds, setRounds] = useState(10);
  const [cloudOk, allowCloud] = useState(false);
  const reading = d.kind === "pronounce";
  const mine = d.reader === uid;
  const consent = players.find((p) => p.id === uid)?.consent_local;
  const poll = d.kind === "pick" || d.kind === "balance";
  const blind =
    d.kind === "liar" &&
    (phase === "WAITING" ? variant : d.variant) === "blind";
  const [teams, T] = useState(2),
    [labels, L] = useState<Record<number, string>>({}),
    [more, M] = useState(false);
  const owner = uid === host,
    wait = phase === "WAITING",
    end = phase === "FINISHED",
    n = players.length;
  const name = (id: string) =>
    players.find((p) => p.id === id)?.name || departed?.[id]?.name || id;
  const drawn =
    d.draw_ids?.map((id) => ({ id, name: name(id), score: 0 })) || players;
  const min = d.kind === "liar" ? 3 : 2;
  const choices = d.options
    ? d.options.map((_, i) => String(i))
    : players.map((p) => p.id);
  const option = (id: string) => (d.options ? d.options[Number(id)] : name(id));
  const max = Math.max(...Object.values(d.counts || {}));
  return (
    <main className="center party-room">
      <header>
        <b>
          ZASMINE<span>✦</span>
        </b>
        {solo ? (
          <button onClick={leave}>← 체험 목록</button>
        ) : (
          <span>{n} / 10명</span>
        )}
      </header>
      <div
        className="game-pane"
        data-live={phase === "PARTY" && d.kind !== "quiz"}
      >
        {phase === "PARTY" && d.kind !== "quiz" ? (
          <small>
            {d.kind === "liar"
              ? blind
                ? "바보라이어"
                : "일반 라이어"
              : title(d.kind)}
          </small>
        ) : (
          <>
            <small>
              {wait ? "대기실" : end ? "결과 발표" : "게임 진행 중"}
            </small>
            <h1>{title(d.kind)}</h1>
            {solo && <small>혼자 체험하기 · 가상 참가자 {n - 1}명</small>}
            {(wait || (!reading && !poll)) && (
              <p>
                {blind
                  ? "모두가 제시어를 받지만 한 명만 다른 단어예요. 자신이 라이어인지도 모른 채 힌트를 말하고 서로 지목해요. 최다 득표 동률이면 라이어가 이겨요. 잡힌 라이어도 30초 안에 시민 제시어를 한 번에 맞히면 역전해요."
                  : rules[d.kind]}
              </p>
            )}
            <div className="members">
              {players.map((p) => (
                <span key={p.id}>
                  {p.avatar_url && (
                    <img
                      alt=""
                      referrerPolicy="no-referrer"
                      src={p.avatar_url}
                    />
                  )}
                  {host === p.id ? "♛ " : ""}
                  {name(p.id)}
                  {d.kind === "quiz" && !wait && " · " + p.score + "점"}
                  {uid === p.id ? " (나)" : ""}
                  {reading && wait && (p.ready ? " ✓ 준비" : " · 대기")}
                  {p.connected === false ? " · 연결 끊김" : ""}
                </span>
              ))}
            </div>
          </>
        )}
        {!reading && warning && <p role="status">{warning}</p>}
        {reading && !end && !solo && (
          <>
            {wait && (
              <p>
                현재 차례의 음성만 {cloud ? "Modal" : "게임 PC"}에서 한국어로
                인식해요. 음성과 대화는 저장하지 않아요. 동의를 철회하면 게임이
                종료돼요.
              </p>
            )}
            {unavailable && <p role="status">{unavailable}</p>}
            {wait && cloud && !consent && (
              <label className="cloud-consent">
                <input
                  type="checkbox"
                  checked={cloudOk}
                  onChange={(e) => allowCloud(e.target.checked)}
                />
                한국어 인식을 위해 내 Discord 음성 구간을 외부 서비스 Modal로
                전송하는 데 동의해요.
              </label>
            )}
            {wait && !consent && (
              <button
                disabled={cloud && !cloudOk}
                className="primary"
                onClick={() =>
                  send("voice.consent", {
                    consent_local: true,
                    consent_cloud: !!cloud && (cloudOk || !!consent),
                    ready: true,
                  })
                }
              >
                음성 인식에 동의하고 준비
              </button>
            )}
            {wait && consent && !players.find((p) => p.id === uid)?.ready && (
              <button
                className="primary"
                onClick={() =>
                  send("voice.consent", {
                    consent_local: true,
                    consent_cloud: !!cloud && (cloudOk || !!consent),
                    ready: true,
                  })
                }
              >
                준비
              </button>
            )}
            {voice === "connecting" && (
              <p role="status">봇이 음성 채널에 연결 중이에요…</p>
            )}
            {(warning || voice === "failed") && (
              <p role="alert">{warning || "음성 연결을 확인해 주세요."}</p>
            )}
          </>
        )}
        {wait && (
          <>
            {owner && d.kind === "liar" && (
              <div className="party-settings">
                <h3>진행 방식</h3>
                <div>
                  {[
                    ["classic", "일반 라이어"],
                    ["blind", "바보라이어"],
                  ].map(([id, label]) => (
                    <button
                      key={id}
                      aria-pressed={variant === id}
                      onClick={() => setVariant(id)}
                    >
                      {label}
                    </button>
                  ))}
                </div>
                <h3>공통 주제</h3>
                <div>
                  {d.categories?.map((c) => (
                    <button
                      key={c}
                      aria-pressed={category === c}
                      onClick={() => setCategory(c)}
                    >
                      {c}
                    </button>
                  ))}
                </div>
              </div>
            )}
            {owner && poll && (
              <div className="party-settings">
                <h3>몇 문제로 할까요?</h3>
                {[5, 10, 15, 20].map((i) => (
                  <button
                    key={i}
                    aria-pressed={rounds === i}
                    onClick={() => setRounds(i)}
                  >
                    {i}문제
                  </button>
                ))}
                <p>전원 투표 후 6초 동안 결과를 보여주고 자동으로 넘어가요.</p>
              </div>
            )}
            {owner && d.kind === "teams" && (
              <label>
                팀 수{" "}
                <select
                  value={Math.min(n, teams)}
                  onChange={(e) => T(Number(e.target.value))}
                >
                  {Array.from({ length: n - 1 }, (_, i) => (
                    <option key={i} value={i + 2}>
                      {i + 2}팀
                    </option>
                  ))}
                </select>
              </label>
            )}
            {owner && d.kind === "ladder" && (
              <div className="ladder-fields">
                {players.map((p, i) => (
                  <input
                    key={p.id}
                    aria-label={`도착 칸 ${i + 1}`}
                    maxLength={24}
                    value={labels[i] || ""}
                    placeholder={i ? "통과" : "당첨"}
                    onChange={(e) => L({ ...labels, [i]: e.target.value })}
                  />
                ))}
              </div>
            )}
            <p>
              {n < min
                ? `최소 ${min}명이 필요해요. 같은 채널에서 친구를 초대하세요.`
                : owner
                  ? "모두 모이면 시작하세요."
                  : "방장이 시작하면 게임이 열려요."}
            </p>
            {owner && (
              <button
                className="primary"
                disabled={
                  n < min ||
                  players.some((p) => p.connected === false) ||
                  (reading &&
                    (!!unavailable ||
                      !players.every((p) => p.ready) ||
                      voice === "connecting"))
                }
                onClick={() =>
                  reading
                    ? send("game.start")
                    : send("party.start", {
                        category,
                        variant,
                        rounds,
                        teams: Math.min(n, teams),
                        labels: players.map(
                          (_, i) => labels[i]?.trim() || (i ? "통과" : "당첨"),
                        ),
                      })
                }
              >
                시작
              </button>
            )}
            <button onClick={leave}>퇴장</button>
          </>
        )}
        {reading && phase === "PARTY" && (
          <div className="reading">
            {d.last && (
              <p role="status">
                {name(d.last.player)} ·{" "}
                {d.last.passed ? (
                  d.last.length + "장 통과!"
                ) : (
                  <>
                    {d.last.card}번째 카드 ·{" "}
                    {
                      {
                        repeat: "소리 반복",
                        pause: "긴 멈춤",
                        mismatch: "발음 또는 순서가 달라요",
                        incomplete: "시간 내에 다 읽지 못했어요",
                      }[d.last.reason || "mismatch"]
                    }
                    <br />
                    벌점 +1 · 카드 초기화
                  </>
                )}
              </p>
            )}
            <h2>{mine ? "내" : name(d.reader!) + "님"} 차례</h2>
            {d.stage === "place" && (
              <section className="placement">
                <small>
                  {mine
                    ? "붙일 위치를 고르세요"
                    : "붙일 위치를 고르는 중이에요"}
                </small>
                <strong>{d.pending}</strong>
                {mine && (
                  <>
                    <div className="placement-ends">
                      <button
                        className={d.side === "left" ? "primary" : ""}
                        onClick={() => send("party.place", { position: 0 })}
                      >
                        ← 왼쪽 끝
                      </button>
                      <button
                        className={d.side === "right" ? "primary" : ""}
                        onClick={() =>
                          send("party.place", { position: d.cards!.length })
                        }
                      >
                        오른쪽 끝 →
                      </button>
                    </div>
                    {d.cards!.length > 1 && (
                      <select
                        value=""
                        aria-label="카드 사이에 넣기"
                        onChange={(e) => {
                          if (e.target.value)
                            send("party.place", {
                              position: Number(e.target.value),
                            });
                        }}
                      >
                        <option value="" disabled>
                          카드 사이에 넣기
                        </option>
                        {d.cards!.slice(1).map((word, i) => (
                          <option key={i} value={i + 1}>
                            {i + 1}번 {d.cards![i]} · {i + 2}번 {word} 사이
                          </option>
                        ))}
                      </select>
                    )}
                  </>
                )}
              </section>
            )}
            {d.stage === "read" && (
              <p>
                {d.cards!.length === 1
                  ? "첫 카드"
                  : d.position! + 1 + "번째에 추가"}{" "}
                · {Math.ceil(remaining)}초
              </p>
            )}
            <div className="reading-strip">
              {d.cards?.map((word, i) => (
                <div
                  key={i}
                  data-new={i === d.position}
                  data-done={i < (d.progress || 0)}
                >
                  <small>
                    {i + 1} {i === d.position && "NEW"}
                  </small>
                  {word}
                </div>
              ))}
            </div>
            {d.stage === "retry" && (
              <p>
                인식된 말이 없어요. 마이크를 확인하고 다시 읽어 주세요. 벌점은
                없어요.
              </p>
            )}
            {d.stage === "read" ? (
              <>
                <p>
                  {mine
                    ? "왼쪽부터 자연스럽게 읽으세요. 카드 사이에는 잠깐 쉬어도 돼요."
                    : "지금은 듣는 차례예요."}
                </p>
                {solo && mine && (
                  <>
                    <p>혼자 체험 · 실제 음성 없이 판정을 선택하세요.</p>
                    {[true, false].map((passed) => (
                      <button
                        key={String(passed)}
                        onClick={() => send("demo.read", { passed })}
                      >
                        {passed ? "통과 체험" : "실패 체험"}
                      </button>
                    ))}
                  </>
                )}
              </>
            ) : d.stage === "place" ? null : mine ? (
              <button className="primary" onClick={() => send("party.draw")}>
                {d.stage === "retry" ? "다시 읽기" : "카드 뽑기"}
              </button>
            ) : (
              <p>카드를 기다리고 있어요.</p>
            )}
            <div className="members">
              {players.map((p) => (
                <span key={p.id}>
                  {name(p.id)} · 벌점 {-p.score}
                </span>
              ))}
            </div>
            {owner && (
              <button onClick={() => send("game.stop")}>게임 종료</button>
            )}
          </div>
        )}
        {reading && !end && consent && !solo && (
          <button
            onClick={() => send("voice.consent", { consent_local: false })}
          >
            음성 동의 철회
          </button>
        )}
        {phase === "PARTY" && d.kind === "quiz" && (
          <>
            <small>
              {d.number} / 10 ·{" "}
              {d.answer ? "정답 공개" : Math.ceil(remaining) + "초"}
            </small>
            <div className={d.picture ? "quiz-picture" : "role-box"}>
              {d.picture ? d.prompt : "“" + d.prompt + "”"}
            </div>
            {d.answer ? (
              <h2>
                {d.answer} · {d.solved ? name(d.solved) + " +1점" : "시간 초과"}
              </h2>
            ) : (
              <>
                <form
                  key={d.number}
                  className="quiz-input"
                  onSubmit={(e) => {
                    e.preventDefault();
                    const field = e.currentTarget.elements.namedItem(
                      "answer",
                    ) as HTMLInputElement;
                    if (!field.value.trim()) return;
                    send("party.answer", { value: field.value });
                    field.value = "";
                    field.focus();
                  }}
                >
                  <input
                    autoFocus
                    required
                    maxLength={50}
                    name="answer"
                    autoComplete="off"
                    aria-label="정답"
                    placeholder="정답을 입력하세요"
                  />
                  <button className="primary">제출</button>
                </form>
                {d.missed && <p role="status">다시 도전해 보세요!</p>}
              </>
            )}
            {owner && (
              <button onClick={() => send("game.stop")}>게임 종료</button>
            )}
          </>
        )}
        {phase === "PARTY" && d.guessing && d.liar && (
          <div className="last-guess">
            <p>
              {d.topic} · {Math.ceil(remaining)}초 남음
            </p>
            {uid === d.liar ? (
              <>
                <h2>시민들의 제시어는?</h2>
                <p>한 번만 맞히면 역전이에요.</p>
                <form
                  className="quiz-input"
                  onSubmit={(e) => {
                    e.preventDefault();
                    const field = e.currentTarget.elements.namedItem(
                      "answer",
                    ) as HTMLInputElement;
                    const value = field.value.trim();
                    if (value) send("party.answer", { value });
                  }}
                >
                  <input
                    required
                    autoFocus
                    maxLength={50}
                    name="answer"
                    aria-label="시민 제시어"
                    placeholder="제시어 입력"
                    autoComplete="off"
                  />
                  <button className="primary">정답 제출</button>
                </form>
              </>
            ) : (
              <>
                <h2>{name(d.liar)}님의 마지막 기회</h2>
                <p>
                  라이어가 제시어를 맞히는 중이에요. 정답은 비밀로 해 주세요!
                </p>
              </>
            )}
          </div>
        )}
        {phase === "PARTY" && d.kind !== "quiz" && !reading && !d.guessing && (
          <>
            {players.some((p) => p.connected === false) && (
              <p role="status">
                연결 끊김 ·{" "}
                {players
                  .filter((p) => p.connected === false)
                  .map((p) => name(p.id))
                  .join(", ")}
              </p>
            )}
            {poll && (
              <div className="poll-progress">
                <b>
                  {d.number} / {d.total}
                </b>
                <progress value={d.number} max={d.total} />
              </div>
            )}
            {d.kind === "liar" ? (
              <>
                <h2>{d.topic}</h2>
                <div className="secret-card">
                  <small>{blind ? "나의 제시어" : d.role}</small>
                  <strong>{d.word || "제시어를 추리하세요"}</strong>
                </div>
                <p>한 명씩 설명하고 라이어를 지목하세요.</p>
              </>
            ) : (
              <h2>{d.topic}</h2>
            )}
            {poll && d.counts ? (
              <div className="poll-reveal">
                <Bars counts={d.counts} ids={choices} option={option} />
                <p>{Math.ceil(remaining)}초 뒤 다음 질문</p>
                {owner && (
                  <button
                    className="primary"
                    onClick={() => send("party.next")}
                  >
                    다음 질문
                  </button>
                )}
              </div>
            ) : (
              <>
                <p>
                  {d.voted ? "투표 완료" : "투표"} · {d.votes} / {n}
                </p>
                <div
                  className={
                    "vote-list " + (d.kind === "balance" ? "versus" : "")
                  }
                >
                  {choices
                    .filter((id) => d.kind !== "liar" || uid !== id)
                    .map((id) => (
                      <button
                        disabled={d.voted}
                        key={id}
                        onClick={() => send("party.vote", { value: id })}
                      >
                        {d.kind === "balance" && (
                          <small>{id === "0" ? "A" : "B"}</small>
                        )}
                        {option(id)}
                      </button>
                    ))}
                </div>
              </>
            )}
            {owner && (
              <button onClick={() => send("game.stop")}>
                {poll ? "여기까지 집계" : "게임 종료"}
              </button>
            )}
          </>
        )}
        {end && (
          <div className="outcome">
            {reading && (
              <>
                <h2>최종 벌점</h2>
                {[...players]
                  .sort((a, b) => b.score - a.score)
                  .map((p) => (
                    <div key={p.id} className="result-line">
                      <b>
                        {1 + players.filter((q) => q.score > p.score).length}위
                        · {name(p.id)}
                      </b>
                      벌점 {-p.score}
                    </div>
                  ))}
              </>
            )}
            {d.results && (
              <PollHistory
                results={d.results}
                ids={[
                  ...new Set([
                    ...players.map((p) => p.id),
                    ...Object.keys(departed || {}),
                  ]),
                ]}
                name={name}
              />
            )}
            {d.cancelled && <h2>게임을 종료했어요</h2>}
            {d.kind === "quiz" &&
              [...players]
                .sort((a, b) => b.score - a.score)
                .map((p) => (
                  <div
                    key={p.id}
                    className="result-line"
                    data-top={
                      p.score === Math.max(...players.map((v) => v.score))
                    }
                  >
                    <b>
                      {1 + players.filter((v) => v.score > p.score).length}위 ·{" "}
                      {name(p.id)}
                    </b>
                    {p.score}점
                  </div>
                ))}
            {d.teams?.map((team, i) => (
              <div className="result-line" key={i}>
                <b>{i + 1}팀</b>
                {team.map(name).join(" · ")}
              </div>
            ))}
            {d.winner && (
              <Wheel players={drawn} winner={d.winner} name={name} />
            )}
            {d.bottom && <Ladder data={d} players={drawn} name={name} />}
            {d.liar && (
              <h2>
                {d.guess_result === "correct"
                  ? "라이어 역전승"
                  : d.caught
                    ? "시민 승리"
                    : "라이어 승리"}{" "}
                · 라이어는 {name(d.liar)}
                {d.guess_result === "timeout" && <small> · 시간 초과</small>}
                {d.guess_result === "wrong" && <small> · 오답</small>}
                <br />
                {blind ? (
                  <>
                    공통 단어 · {d.word}
                    <br />
                    라이어 단어 · {d.odd_word}
                  </>
                ) : (
                  "제시어는 " + d.word
                )}
              </h2>
            )}
            {d.counts && (
              <>
                <h3>{d.topic}</h3>
                {choices.map((id) => (
                  <div
                    className="result-line"
                    key={id}
                    data-top={d.counts?.[id] === max}
                  >
                    <b>{option(id)}</b>
                    <span>{d.counts?.[id] || 0}표</span>
                  </div>
                ))}
              </>
            )}
            {owner && (
              <button className="primary" onClick={() => send("game.rematch")}>
                다시 하기
              </button>
            )}
          </div>
        )}
        {owner && (wait || end) && (
          <>
            {!solo && n > 1 && (
              <select
                aria-label="방장 넘기기"
                value=""
                onChange={(e) => {
                  if (confirm(name(e.target.value) + "님에게 방장을 넘길까요?"))
                    send("game.transfer_host", { player_id: e.target.value });
                }}
              >
                <option disabled value="">
                  방장 넘기기
                </option>
                {players
                  .filter((p) => p.id !== uid && p.connected !== false)
                  .map((p) => (
                    <option key={p.id} value={p.id}>
                      {name(p.id)}
                    </option>
                  ))}
              </select>
            )}
            <button onClick={() => M(!more)}>다른 게임 선택</button>
            {more && (
              <Catalog choose={(kind) => send("game.select", { kind })} />
            )}
          </>
        )}
        {error && <p role="alert">{error}</p>}
      </div>
    </main>
  );
}

function Wheel({
  players,
  winner,
  name,
}: {
  players: Person[];
  winner: string;
  name: (id: string) => string;
}) {
  const arc = 360 / players.length;
  const angle = 1440 - (players.findIndex((p) => p.id === winner) + 0.5) * arc;
  return (
    <div className="wheel-box">
      <div
        className="wheel"
        style={{
          background:
            "conic-gradient(" +
            players
              .map(
                (_, i) =>
                  `hsl(${(i * 360) / players.length + 205} 55% 39%) ${arc * i}deg ${arc * (i + 1)}deg`,
              )
              .join(",") +
            ")",
          transform: `rotate(${angle}deg)`,
        }}
      >
        {players.map((p, i) => (
          <b
            key={p.id}
            style={{
              transform: `rotate(${(i + 0.5) * arc}deg) translateY(-85px) rotate(90deg)`,
            }}
          >
            {name(p.id)}
          </b>
        ))}
      </div>
      <h2>당첨 · {name(winner)}</h2>
    </div>
  );
}

function Ladder({
  data,
  players,
  name,
}: {
  data: PartyState;
  players: Person[];
  name: (id: string) => string;
}) {
  const steps = data.steps!,
    bottom = data.bottom!,
    height = steps.length * 12 + 28,
    x = (i: number) => 20 + i * 36;
  return (
    <>
      <svg
        className="ladder"
        viewBox={`0 0 ${x(players.length) - 16} ${height}`}
        aria-label="사다리 경로"
      >
        {players.map((p, i) => (
          <g key={p.id}>
            <text x={x(i)} y={11}>
              {i + 1}
            </text>
            <path d={`M${x(i)} 15 V${height - 12}`} />
            <text x={x(i)} y={height - 1}>
              {i + 1}
            </text>
          </g>
        ))}
        {steps.map((v, i) => (
          <path key={i} d={`M${x(v)} ${20 + i * 12} h36`} />
        ))}
      </svg>
      {players.map((p, i) => (
        <div className="result-line" key={p.id}>
          <b>
            {i + 1}. {name(p.id)}
          </b>
          <span>
            → {bottom.indexOf(i) + 1}번 · {data.labels![bottom.indexOf(i)]}
          </span>
        </div>
      ))}
    </>
  );
}

function Bars({
  counts,
  ids,
  option,
}: {
  counts: Record<string, number>;
  ids: string[];
  option: (id: string) => string;
}) {
  const total = Object.values(counts).reduce((a, b) => a + b, 0);
  const max = Math.max(...Object.values(counts));
  return (
    <div className="poll-bars">
      {ids.map((id) => {
        const votes = counts[id] || 0,
          pct = Math.round((votes * 100) / total);
        return (
          <div key={id} data-lead={votes === max}>
            <div>
              <b>{option(id)}</b>
              <span>
                {votes}표 · {pct}%
              </span>
            </div>
            <div className="bar-track">
              <div style={{ width: pct + "%" }} />
            </div>
          </div>
        );
      })}
    </div>
  );
}
function PollHistory({
  results,
  ids,
  name,
}: {
  results: Poll[];
  ids: string[];
  name: (id: string) => string;
}) {
  const balance = !!results[0]?.options;
  const totals = Object.fromEntries(
    ids.map((id) => [id, results.reduce((n, r) => n + (r.counts[id] || 0), 0)]),
  );
  const unanimous = results.filter(
    (r) => Object.keys(r.counts).length === 1,
  ).length;
  return (
    <div className="poll-history">
      <h2>
        {results.length}문제 ·{" "}
        {balance
          ? "만장일치 " + unanimous + "번"
          : "최다 지목 " +
            ids
              .filter((id) => totals[id] === Math.max(...Object.values(totals)))
              .map(name)
              .join(", ")}
      </h2>
      {!balance && (
        <Bars
          ids={[...ids].sort((a, b) => totals[b] - totals[a])}
          counts={totals}
          option={name}
        />
      )}
      {results.map((r, i) => (
        <details key={i} open={i === results.length - 1}>
          <summary>
            {i + 1}. {r.topic}
            {r.options && <span> {r.options.join(" vs ")}</span>}
          </summary>
          <Bars
            counts={r.counts}
            ids={balance ? ["0", "1"] : ids}
            option={(id) => r.options?.[Number(id)] ?? name(id)}
          />
        </details>
      ))}
    </div>
  );
}
