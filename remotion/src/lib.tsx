import React from 'react';
import {spring, useCurrentFrame, useVideoConfig, interpolate, Easing} from 'remotion';
import {BangMau} from './types';
import {FONT} from './fonts';

// Vùng an toàn 9:16 (skill 04): chữ trong x 120–888, y 288–1248; phụ đề chiếm dải 1080–1248.
export const SAFE = {left: 120, right: 888, top: 300, bottom: 1060, capBottom: 1248};
export const SPR = {
  vao: {damping: 16, stiffness: 140, mass: 0.9},   // ~ damping ratio 0.75: đáp có đuôi dài, sang
  nay: {damping: 11, stiffness: 200, mass: 0.7},   // huy hiệu/số đáp
  em: {damping: 22, stiffness: 110, mass: 1},
};
export const useSpring = (delay = 0, cfg: keyof typeof SPR = 'vao') => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  return spring({frame: f - delay, fps, config: SPR[cfg]});
};
export const easeOut = Easing.bezier(0.16, 1, 0.3, 1);
export const ramp = (f: number, a: number, b: number) => interpolate(f, [a, b], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: easeOut});

export const fitSize = (text: string, max: number, min: number, perLine = 14) => {
  const n = [...(text || '')].length;
  if (n <= perLine * 0.6) return max;
  const s = max * Math.sqrt((perLine * 1.1) / Math.max(n, 1));
  return Math.round(Math.max(min, Math.min(max, s)));
};

/** Tô màu từ khoá (1 cụm) trong câu. */
export const Hl: React.FC<{text: string; kw?: string; color: string; style?: React.CSSProperties}> = ({text, kw, color, style}) => {
  if (!kw || !text) return <span style={style}>{text}</span>;
  const i = text.toLowerCase().indexOf(kw.toLowerCase());
  if (i < 0) return <span style={style}>{text}</span>;
  return <span style={style}>{text.slice(0, i)}<span style={{color}}>{text.slice(i, i + kw.length)}</span>{text.slice(i + kw.length)}</span>;
};

/** Chữ vào từng từ: mờ 6px -> 0, cách 2–3 frame; đáp xong đứng yên. */
export const WordsIn: React.FC<{text: string; kw?: string; c: BangMau; size: number; weight?: number; delay?: number; gap?: number; color?: string; align?: 'center' | 'left'}> =
({text, kw, c, size, weight = 800, delay = 0, gap = 3, color, align = 'center'}) => {
  const f = useCurrentFrame();
  const words = (text || '').split(/\s+/).filter(Boolean);
  const kwl = (kw || '').toLowerCase().split(/\s+/).filter(Boolean);
  return (
    <div style={{fontFamily: FONT, fontWeight: weight, fontSize: size, lineHeight: 1.12, color: color || c.chu, textAlign: align, letterSpacing: -0.5, wordBreak: 'break-word'}}>
      {words.map((w, i) => {
        const t = ramp(f, delay + i * gap, delay + i * gap + 5);
        const isKw = kwl.some((k) => w.toLowerCase().replace(/[.,!?:;]/g, '').includes(k));
        return <span key={i} style={{display: 'inline-block', marginRight: size * 0.25, opacity: t, filter: `blur(${(1 - t) * 6}px)`, color: isKw ? c.nhan_noi_dung : undefined}}>{w}</span>;
      })}
    </div>
  );
};

export const Card: React.FC<{c: BangMau; children: React.ReactNode; style?: React.CSSProperties}> = ({c, children, style}) => (
  <div style={{background: c.be_mat, borderRadius: 36, padding: '44px 48px', boxShadow: '0 24px 60px rgba(0,0,0,.28)', border: `2px solid ${c.chu_phu}22`, ...style}}>{children}</div>
);

export const Pill: React.FC<{bg: string; fg: string; children: React.ReactNode; size?: number; style?: React.CSSProperties}> = ({bg, fg, children, size = 34, style}) => (
  <div style={{display: 'inline-block', background: bg, color: fg, fontFamily: FONT, fontWeight: 800, fontSize: size, padding: `${size * 0.3}px ${size * 0.75}px`, borderRadius: 999, ...style}}>{children}</div>
);

export const Safe: React.FC<{children: React.ReactNode; justify?: React.CSSProperties['justifyContent']}> = ({children, justify = 'center'}) => (
  <div style={{position: 'absolute', left: SAFE.left, width: SAFE.right - SAFE.left, top: SAFE.top, height: SAFE.bottom - SAFE.top, display: 'flex', flexDirection: 'column', justifyContent: justify, alignItems: 'stretch', gap: 28}}>{children}</div>
);

export const contrastText = (hex: string) => {
  const n = parseInt(hex.replace('#', ''), 16);
  const r = (n >> 16) & 255, g = (n >> 8) & 255, b = n & 255;
  return (0.299 * r + 0.587 * g + 0.114 * b) > 150 ? '#0B1220' : '#FFFFFF';
};
export const isLight = (hex: string) => contrastText(hex) !== '#FFFFFF';
