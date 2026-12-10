import React from 'react';
import {AbsoluteFill, Audio, Img, Sequence, staticFile, useCurrentFrame, useVideoConfig, interpolate} from 'remotion';
import './fonts';
import {FONT} from './fonts';
import {Props, Shot, Word, BangMau} from './types';
import {SCENES} from './Scenes';
import {ramp, SAFE, contrastText, isLight} from './lib';

const Bg: React.FC<{c: BangMau; kind: string}> = ({c, kind}) => (
  <AbsoluteFill style={{background: kind === 'broll_chu_lon' ? c.nen : `radial-gradient(120% 70% at 50% 18%, ${c.be_mat} 0%, ${c.nen} 62%)`}} />
);

/** Chuyển cảnh có nguyên nhân (skill 04): cat | whip | zoom_xuyen | phong_to_vat | doi_mau_nen | morph */
const Enter: React.FC<{kind?: string; c: BangMau; children: React.ReactNode}> = ({kind = 'cat', c, children}) => {
  const f = useCurrentFrame();
  const t = ramp(f, 0, kind === 'whip' ? 7 : 10);
  let style: React.CSSProperties = {};
  if (kind === 'whip') style = {transform: `translateX(${(1 - t) * 1080}px)`, filter: `blur(${(1 - t) * 18}px)`};
  else if (kind === 'zoom_xuyen') style = {transform: `scale(${1.5 - 0.5 * t})`, opacity: t};
  else if (kind === 'phong_to_vat') style = {clipPath: `circle(${t * 120}% at 50% 45%)`};
  else if (kind === 'morph') style = {transform: `scaleX(${0.3 + 0.7 * t})`, filter: `blur(${(1 - t) * 10}px)`};
  return (
    <AbsoluteFill>
      {kind === 'doi_mau_nen' ? <AbsoluteFill style={{background: c.nhan_noi_dung, opacity: 1 - t}} /> : null}
      <AbsoluteFill style={style}>{children}</AbsoluteFill>
    </AbsoluteFill>
  );
};

/** Phụ đề karaoke: nhóm ≤ 6 chữ, ngắt ở dấu câu / nghỉ ≥ 150 ms; mép dưới ≤ y 1248. */
const groupWords = (ws: Word[]) => {
  const out: Word[][] = [];
  let g: Word[] = [];
  ws.forEach((w, i) => {
    g.push(w);
    const nx = ws[i + 1];
    const end = /[.!?…]$/.test(w.text) || (/[,:;]$/.test(w.text) && g.length >= 3);
    if (g.length >= 6 || end || (nx && nx.start - w.end >= 0.15 && g.length >= 2) || (nx && nx.start - w.end >= 0.5) || !nx) { out.push(g); g = []; }
  });
  return out;
};
const Captions: React.FC<{words: Word[]; c: BangMau; kw: string[]}> = ({words, c, kw}) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = f / fps;
  const groups = React.useMemo(() => groupWords(words), [words]);
  const g = groups.find((gr, i) => t >= gr[0].start - 0.05 && t < Math.max(gr[gr.length - 1].end + 0.15, (groups[i + 1]?.[0].start ?? 1e9) - 0.02) && t < gr[gr.length - 1].end + 0.6);
  if (!g) return null;
  const n = g.reduce((a, w) => a + w.text.length + 1, 0);
  const size = n > 34 ? 50 : n > 24 ? 58 : 66;
  return (
    <div style={{position: 'absolute', left: SAFE.left - 20, width: SAFE.right - SAFE.left + 40, bottom: 1920 - SAFE.capBottom, textAlign: 'center'}}>
      <span style={{display: 'inline', background: 'rgba(8,10,18,.62)', boxDecorationBreak: 'clone', WebkitBoxDecorationBreak: 'clone', padding: '6px 18px', borderRadius: 16, lineHeight: 1.5,
        fontFamily: FONT, fontWeight: 800, fontSize: size}}>
        {g.map((w, i) => {
          const on = t >= w.start && t < w.end + 0.05;
          const isKw = w.kw || kw.some((k) => k && w.text.toLowerCase().replace(/[.,!?:;]/g, '') === k);
          const kwColor = isLight(c.nhan_noi_dung) ? c.nhan_noi_dung : c.nhan_kenh;  // phụ đề nền tối: từ khoá phải sáng
          return <span key={i} style={{color: on ? '#FFFFFF' : isKw ? kwColor : 'rgba(255,255,255,.78)', textShadow: on ? `0 0 18px ${c.nhan_kenh}` : 'none', borderBottom: on ? `5px solid ${c.nhan_kenh}` : '5px solid transparent'}}>{w.text} </span>;
        })}
      </span>
    </div>
  );
};

export const Video: React.FC<Props> = (p) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const c = p.bang_mau;
  const last = p.shots[p.shots.length - 1];
  const inCta = last && f >= last.from && last.vai_tro === 'cta_ket';
  return (
    <AbsoluteFill style={{background: c.nen}}>
      {p.shots.map((s: Shot, i) => {
        const Comp = SCENES[s.vai_tro] || SCENES.highlight_tu_khoa;
        return (
          <Sequence key={i} from={s.from} durationInFrames={s.dur} name={`${i + 1}. ${s.vai_tro}`}>
            <Bg c={c} kind={s.vai_tro} />
            <Enter kind={i === 0 ? 'cat' : s.chuyen_canh} c={c}><Comp s={s} c={c} kenh={p.kenh} mapSrc={p.map_src} /></Enter>
          </Sequence>
        );
      })}
      {p.lop_phu.phu_de_karaoke !== false && p.words?.length ? <Captions words={p.words} c={c} kw={(p.tu_khoa_all || []).map((x) => x.toLowerCase())} /> : null}
      {p.lop_phu.thanh_tien_trinh !== false ? <div style={{position: 'absolute', left: 0, top: 0, height: 6, width: `${(f / Math.max(1, p.total_frames - 1)) * 100}%`, background: c.nhan_kenh}} /> : null}
      {p.kenh === 'bma' && p.lop_phu.khung_founder && p.founder_src ? (
        <Img src={staticFile(p.founder_src)} style={{position: 'absolute', left: 290, top: 84, width: 500, opacity: ramp(f, 0, 6)}} />
      ) : null}
      {p.kenh === 'cn' && p.lop_phu.nhan_tiep_thi !== false && (f < 5 * fps || inCta) ? (
        <div style={{position: 'absolute', top: 150, left: 0, right: 0, textAlign: 'center'}}>
          <span style={{background: c.nhan_kenh, color: '#FFFFFF', fontFamily: FONT, fontWeight: 700, fontSize: 32, padding: '10px 26px', borderRadius: 999}}>Có link tiếp thị liên kết</span>
        </div>
      ) : null}
      {p.audio_src ? <Audio src={staticFile(p.audio_src)} /> : null}
    </AbsoluteFill>
  );
};
