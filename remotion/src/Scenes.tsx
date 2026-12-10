import React from 'react';
import {AbsoluteFill, Img, OffthreadVideo, staticFile, useCurrentFrame, interpolate} from 'remotion';
import {BangMau, Shot} from './types';
import {FONT, MONO} from './fonts';
import {Card, Hl, Pill, Safe, WordsIn, fitSize, ramp, useSpring, contrastText, SAFE} from './lib';

type SP = {s: Shot; c: BangMau; kenh: 'bma' | 'cn'; mapSrc?: string | null};
const P = (s: Shot) => s.tham_so || {};
const src = (p?: string | null) => (p ? (p.startsWith('http') ? p : staticFile(p)) : undefined);

// 1. hook_kinetic – chữ đập/tách từ, cỡ lớn
const HookKinetic: React.FC<SP> = ({s, c}) => {
  const f = useCurrentFrame();
  const words = (s.chu || '').split(/\s+/).filter(Boolean);
  const kieu = P(s).kieu || 'dap';
  const size = fitSize(s.chu, P(s).co_chu === 'xl' ? 120 : 150, 84, 10);
  const kw = (s.tu_khoa || '').toLowerCase();
  return (
    <Safe>
      <div style={{fontFamily: FONT, fontWeight: 800, fontSize: size, lineHeight: 1.05, color: c.chu, textAlign: 'center', letterSpacing: -1}}>
        {words.map((w, i) => {
          const d = kieu === 'tach_tu' ? i * 4 : i * 2;
          const t = ramp(f, d, d + 7);
          const sc = kieu === 'dap' ? interpolate(t, [0, 1], [1.5, 1]) : 1;
          const y = kieu === 'tach_tu' ? (1 - t) * 60 : 0;
          const isKw = kw && kw.includes(w.toLowerCase().replace(/[.,!?]/g, ''));
          return <span key={i} style={{display: 'inline-block', marginRight: size * 0.22, opacity: t, transform: `translateY(${y}px) scale(${sc})`, filter: `blur(${(1 - t) * 8}px)`, color: isKw ? c.nhan_noi_dung : undefined}}>{w}</span>;
        })}
      </div>
    </Safe>
  );
};

// 2. teaser_cai_moc – huy hiệu "LÁT NỮA" + nội dung cài
const Teaser: React.FC<SP> = ({s, c}) => {
  const a = useSpring(0, 'nay');
  const b = useSpring(8);
  return (
    <Safe>
      <div style={{textAlign: 'center', transform: `scale(${0.6 + 0.4 * a})`, opacity: a}}>
        <Pill bg={c.nhan_noi_dung} fg={contrastText(c.nhan_noi_dung)} size={40}>⏳ LÁT NỮA</Pill>
      </div>
      <div style={{opacity: b, transform: `translateY(${(1 - b) * 40}px)`}}>
        <Card c={c}><WordsIn text={s.chu} kw={s.tu_khoa} c={c} size={fitSize(s.chu, 96, 60, 12)} delay={8} /></Card>
      </div>
    </Safe>
  );
};

// 3. headline_tin – nguồn + ngày + tiêu đề (+ ảnh trang nguồn)
const Headline: React.FC<SP> = ({s, c}) => {
  const a = useSpring(0);
  const p = P(s);
  return (
    <Safe>
      {s.anh_src ? <div style={{height: 380, borderRadius: 28, overflow: 'hidden', opacity: a, border: `3px solid ${c.chu_phu}44`}}><Img src={src(s.anh_src)!} style={{width: '100%', height: '100%', objectFit: 'cover', objectPosition: 'top'}} /></div> : null}
      <div style={{display: 'flex', gap: 16, justifyContent: 'center', opacity: a}}>
        {p.nguon ? <Pill bg={c.be_mat} fg={c.chu} size={32}>{p.kieu === 'trich' ? '“ ' : '📰 '}{p.nguon}</Pill> : null}
        {p.ngay ? <Pill bg={c.nhan_noi_dung} fg={contrastText(c.nhan_noi_dung)} size={32}>{p.ngay}</Pill> : null}
      </div>
      <WordsIn text={s.chu} kw={s.tu_khoa} c={c} size={fitSize(s.chu, 104, 64, 12)} delay={6} />
    </Safe>
  );
};

// 4. the_so_lieu – số lớn đếm lên
const SoLieu: React.FC<SP> = ({s, c}) => {
  const f = useCurrentFrame();
  const p = P(s);
  const raw = String(p.so ?? (s.chu.match(/[\d.,]+/) || [''])[0]);
  const num = parseFloat(raw.replace(/\./g, '').replace(',', '.'));
  const t = ramp(f, 2, 26);
  const shown = !isNaN(num) && p.dem_len !== false ? (Number.isInteger(num) ? Math.round(num * t).toLocaleString('vi-VN') : (num * t).toFixed(1).replace('.', ',')) : raw;
  const a = useSpring(0, 'nay');
  return (
    <Safe>
      <Card c={c} style={{textAlign: 'center', transform: `scale(${0.85 + 0.15 * a})`}}>
        <div style={{fontFamily: FONT, fontWeight: 800, fontSize: fitSize(shown + (p.don_vi || ''), 230, 120, 6), color: c.nhan_noi_dung, lineHeight: 1}}>
          {shown}<span style={{fontSize: '0.45em', color: c.chu}}>{p.don_vi || ''}</span>
        </div>
        <div style={{marginTop: 24}}><WordsIn text={p.nhan || s.chu} kw={s.tu_khoa} c={c} size={60} weight={700} delay={10} /></div>
        {p.tai_ngay || p.nguon ? <div style={{marginTop: 18, fontFamily: FONT, fontWeight: 500, fontSize: 34, color: c.chu_phu}}>{p.tai_ngay ? `tại ngày ${p.tai_ngay}` : ''}{p.nguon ? ` · nguồn: ${p.nguon}` : ''}</div> : null}
      </Card>
    </Safe>
  );
};

// 5. bieu_do – cột ngang
const BieuDo: React.FC<SP> = ({s, c}) => {
  const f = useCurrentFrame();
  const data: {nhan: string; gia_tri: number}[] = (P(s).du_lieu || []).slice(0, 5);
  const max = Math.max(1, ...data.map((d) => Number(d.gia_tri) || 0));
  return (
    <Safe>
      <WordsIn text={s.chu} kw={s.tu_khoa} c={c} size={72} />
      <Card c={c}>
        {data.map((d, i) => {
          const t = ramp(f, 6 + i * 4, 26 + i * 4);
          return (
            <div key={i} style={{marginBottom: 22}}>
              <div style={{display: 'flex', justifyContent: 'space-between', fontFamily: FONT, fontWeight: 700, fontSize: 38, color: c.chu}}><span>{d.nhan}</span><span>{Math.round((Number(d.gia_tri) || 0) * t)}</span></div>
              <div style={{height: 30, borderRadius: 15, background: c.chu_phu + '33', marginTop: 8}}>
                <div style={{height: 30, borderRadius: 15, width: `${((Number(d.gia_tri) || 0) / max) * 100 * t}%`, background: i === 0 ? c.nhan_noi_dung : c.chu_phu}} />
              </div>
            </div>
          );
        })}
        {P(s).nguon ? <div style={{fontFamily: FONT, fontSize: 30, color: c.chu_phu}}>Nguồn: {P(s).nguon}</div> : null}
      </Card>
    </Safe>
  );
};

// 6. so_sanh_chia_doi – trên/dưới, quét
const SoSanh: React.FC<SP> = ({s, c}) => {
  const f = useCurrentFrame();
  const p = P(s);
  const tr = p.trai || {tieu_de: 'Trước', y: ''};
  const ph = p.phai || {tieu_de: 'Sau', y: ''};
  const t1 = ramp(f, 0, 12), t2 = ramp(f, 10, 24);
  const box = (o: any, t: number, hi: boolean) => (
    <Card c={c} style={{clipPath: `inset(0 ${(1 - t) * 100}% 0 0 round 36px)`, borderLeft: `10px solid ${hi ? c.nhan_noi_dung : c.chu_phu}`}}>
      <div style={{fontFamily: FONT, fontWeight: 700, fontSize: 40, color: hi ? c.nhan_noi_dung : c.chu_phu}}>{o.tieu_de}</div>
      <div style={{fontFamily: FONT, fontWeight: 800, fontSize: fitSize(o.y || '', 76, 48, 14), color: c.chu, marginTop: 8}}>{o.y}</div>
    </Card>
  );
  return (
    <Safe>
      {s.chu ? <WordsIn text={s.chu} kw={s.tu_khoa} c={c} size={64} /> : null}
      {box(tr, t1, false)}
      {box(ph, t2, true)}
    </Safe>
  );
};

// 7. quy_trinh_buoc – bước dọc, bước đang nói sáng
const QuyTrinh: React.FC<SP> = ({s, c}) => {
  const f = useCurrentFrame();
  const buoc: string[] = (P(s).buoc || s.chu.split(/→|->|,/)).map((x: string) => String(x).trim()).filter(Boolean).slice(0, 4);
  const sang = Math.min(buoc.length - 1, Math.floor(interpolate(f, [8, Math.max(9, s.dur - 10)], [0, buoc.length], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'})));
  return (
    <Safe>
      {buoc.map((b, i) => {
        const t = ramp(f, i * 4, i * 4 + 10);
        const on = i === sang;
        return (
          <div key={i} style={{display: 'flex', alignItems: 'center', gap: 28, opacity: t * (on ? 1 : 0.45), transform: `translateX(${(1 - t) * -60}px) scale(${on ? 1.04 : 1})`}}>
            <div style={{width: 110, height: 110, borderRadius: 55, background: on ? c.nhan_noi_dung : c.be_mat, color: on ? contrastText(c.nhan_noi_dung) : c.chu, fontFamily: FONT, fontWeight: 800, fontSize: 56, display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0}}>{i + 1}</div>
            <div style={{fontFamily: FONT, fontWeight: 800, fontSize: fitSize(b, 80, 48, 12), color: c.chu}}>{b}</div>
          </div>
        );
      })}
    </Safe>
  );
};

// 8. checklist_pop
const Checklist: React.FC<SP> = ({s, c}) => {
  const f = useCurrentFrame();
  const muc: {chu: string; dau?: string}[] = (P(s).muc || s.chu.split(/[,;·]/).map((x) => ({chu: x.trim(), dau: 'dung'}))).filter((m: any) => m.chu).slice(0, 3);
  return (
    <Safe>
      {P(s).muc && s.chu ? <WordsIn text={s.chu} kw={s.tu_khoa} c={c} size={64} /> : null}
      {muc.map((m, i) => {
        const d = 4 + i * 7;
        const t = ramp(f, d, d + 8);
        const ok = m.dau !== 'sai';
        return (
          <Card key={i} c={c} style={{display: 'flex', alignItems: 'center', gap: 26, padding: '30px 36px', opacity: t, transform: `scale(${0.9 + 0.1 * t})`}}>
            <div style={{width: 76, height: 76, borderRadius: 38, flexShrink: 0, background: ok ? c.nhan_noi_dung : '#EF4444', color: ok ? contrastText(c.nhan_noi_dung) : '#fff', fontFamily: FONT, fontWeight: 800, fontSize: 48, display: 'flex', alignItems: 'center', justifyContent: 'center'}}>{ok ? '✓' : '✕'}</div>
            <div style={{fontFamily: FONT, fontWeight: 700, fontSize: fitSize(m.chu, 60, 40, 16), color: c.chu}}>{m.chu}</div>
          </Card>
        );
      })}
    </Safe>
  );
};

// 9. man_hinh_thao_tac – khung điện thoại/trình duyệt, camera đẩy vào điểm đang nói
const ManHinh: React.FC<SP> = ({s, c}) => {
  const f = useCurrentFrame();
  const p = P(s);
  const z = p.zoom_vao || {x: 0.5, y: 0.35, ty_le: 1.6};
  const t = ramp(f, 8, Math.max(20, s.dur * 0.6));
  const sc = 1 + (Number(z.ty_le || 1.6) - 1) * t;
  const phone = p.khung !== 'trinh_duyet';
  const W = phone ? 560 : 768, H = phone ? 700 : 520;
  return (
    <Safe>
      <div style={{alignSelf: 'center', width: W, height: H, borderRadius: phone ? 56 : 20, background: '#0f1115', padding: phone ? 18 : 0, boxShadow: '0 30px 80px rgba(0,0,0,.45)', border: `4px solid ${c.chu_phu}55`, overflow: 'hidden', position: 'relative'}}>
        {!phone ? <div style={{height: 44, background: '#1d2129', display: 'flex', gap: 10, alignItems: 'center', paddingLeft: 18}}>{['#ff5f57', '#febc2e', '#28c840'].map((x) => <div key={x} style={{width: 14, height: 14, borderRadius: 7, background: x}} />)}</div> : null}
        <div style={{width: '100%', height: phone ? '100%' : H - 44, overflow: 'hidden', borderRadius: phone ? 40 : 0, position: 'relative', background: c.be_mat}}>
          <div style={{width: '100%', height: '100%', transform: `scale(${sc})`, transformOrigin: `${z.x * 100}% ${z.y * 100}%`}}>
            {s.anh_src ? <Img src={src(s.anh_src)!} style={{width: '100%', height: '100%', objectFit: 'cover', objectPosition: 'top'}} /> : (
              <div style={{padding: 30}}>{[0.9, 0.6, 0.75, 0.5, 0.8].map((w, i) => <div key={i} style={{height: 34, width: `${w * 100}%`, borderRadius: 10, background: i === 2 ? c.nhan_noi_dung : c.chu_phu + '55', marginBottom: 22}} />)}</div>
            )}
          </div>
          {p.con_tro !== false ? <div style={{position: 'absolute', left: `${z.x * 100}%`, top: `${z.y * 100}%`, fontSize: 64, transform: `translate(${(1 - t) * 120}px, ${(1 - t) * 160}px)`}}>👆</div> : null}
        </div>
      </div>
      <WordsIn text={s.chu} kw={s.tu_khoa} c={c} size={fitSize(s.chu, 70, 46, 16)} />
    </Safe>
  );
};

// 10. code_lenh – gõ từng chữ
const CodeLenh: React.FC<SP> = ({s, c}) => {
  const f = useCurrentFrame();
  const p = P(s);
  const txt = String(p.noi_dung || s.chu);
  const n = p.go_tung_chu === false ? txt.length : Math.floor(interpolate(f, [4, Math.max(10, s.dur * 0.7)], [0, txt.length], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}));
  return (
    <Safe>
      {p.noi_dung && s.chu ? <WordsIn text={s.chu} kw={s.tu_khoa} c={c} size={64} /> : null}
      <div style={{background: '#0d1117', borderRadius: 24, padding: '30px 34px', border: `2px solid ${c.nhan_kenh}66`, minHeight: 300}}>
        <div style={{fontFamily: MONO, fontSize: 30, color: '#8b949e', marginBottom: 14}}>{p.kieu === 'terminal' ? '$ terminal' : '› prompt'}</div>
        <div style={{fontFamily: MONO, fontWeight: 500, fontSize: fitSize(txt, 44, 28, 24), color: '#e6edf3', whiteSpace: 'pre-wrap', lineHeight: 1.4}}>
          {txt.slice(0, n)}<span style={{opacity: Math.floor(f / 8) % 2 ? 1 : 0, color: c.nhan_kenh}}>▌</span>
        </div>
      </div>
    </Safe>
  );
};

// 11. so_do_khoi – nút nối nhau, nút đang nói sáng
const SoDo: React.FC<SP> = ({s, c}) => {
  const f = useCurrentFrame();
  const nut: string[] = (P(s).nut || s.chu.split(/→|->|,/)).map((x: string) => String(x).trim()).filter(Boolean).slice(0, 5);
  const sang = P(s).nut_sang ?? Math.min(nut.length - 1, Math.floor(interpolate(f, [6, Math.max(7, s.dur - 8)], [0, nut.length], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'})));
  return (
    <Safe>
      {nut.map((n, i) => {
        const t = ramp(f, i * 5, i * 5 + 10);
        const on = i === sang;
        return (
          <React.Fragment key={i}>
            {i > 0 ? <div style={{alignSelf: 'center', width: 8, height: 46 * t, background: c.chu_phu, borderRadius: 4}} /> : null}
            <div style={{alignSelf: 'center', minWidth: 420, textAlign: 'center', padding: '26px 40px', borderRadius: 26, background: on ? c.nhan_noi_dung : c.be_mat, color: on ? contrastText(c.nhan_noi_dung) : c.chu, fontFamily: FONT, fontWeight: 800, fontSize: fitSize(n, 60, 40, 14), opacity: t, transform: `scale(${on ? 1.05 : 1})`}}>{n}</div>
          </React.Fragment>
        );
      })}
    </Safe>
  );
};

// 12. an_du_doi_thuong
const AnDu: React.FC<SP> = ({s, c}) => {
  const a = useSpring(0), b = useSpring(8, 'nay'), d = useSpring(14);
  const p = P(s);
  const bub = (t: string, k: number) => (
    <div style={{width: 300, height: 300, borderRadius: 150, background: c.be_mat, border: `6px solid ${c.nhan_noi_dung}`, display: 'flex', alignItems: 'center', justifyContent: 'center', textAlign: 'center', padding: 24, fontFamily: FONT, fontWeight: 800, fontSize: fitSize(t, 64, 34, 8), color: c.chu, transform: `scale(${k})`}}>{t}</div>
  );
  return (
    <Safe>
      <div style={{display: 'flex', alignItems: 'center', justifyContent: 'space-between'}}>
        {bub(p.icon_trai || 'AI', a)}
        <div style={{fontFamily: FONT, fontWeight: 800, fontSize: 110, color: c.nhan_noi_dung, opacity: b}}>{p.dau || '='}</div>
        {bub(p.icon_phai || '?', d)}
      </div>
      <WordsIn text={s.chu} kw={s.tu_khoa} c={c} size={fitSize(s.chu, 80, 50, 14)} delay={12} />
    </Safe>
  );
};

// 13. highlight_tu_khoa – gạch chân/khoanh/tô nền quét theo
const Highlight: React.FC<SP> = ({s, c}) => {
  const f = useCurrentFrame();
  const cau = String(P(s).cau || s.chu);
  const kw = s.tu_khoa || '';
  const kieu = P(s).kieu || 'to_nen';
  const t = ramp(f, 10, 22);
  const i = kw ? cau.toLowerCase().indexOf(kw.toLowerCase()) : -1;
  const size = fitSize(cau, 110, 64, 12);
  const a = ramp(f, 0, 8);
  const mark = (w: string) => (
    <span style={{position: 'relative', display: 'inline-block', color: kieu === 'to_nen' ? contrastText(c.nhan_noi_dung) : c.nhan_noi_dung, zIndex: 1}}>
      <span style={{position: 'absolute', left: -8, right: -8, zIndex: -1, transformOrigin: 'left', transform: `scaleX(${t})`, background: c.nhan_noi_dung, borderRadius: 12,
        ...(kieu === 'to_nen' ? {top: '8%', bottom: '4%'} : kieu === 'gach_chan' ? {bottom: -6, height: 12} : {top: -10, bottom: -10, background: 'transparent', border: `6px solid ${c.nhan_noi_dung}`, borderRadius: 999})}} />
      {w}
    </span>
  );
  return (
    <Safe>
      <div style={{fontFamily: FONT, fontWeight: 800, fontSize: size, color: c.chu, textAlign: 'center', lineHeight: 1.18, opacity: a, filter: `blur(${(1 - a) * 6}px)`}}>
        {i < 0 ? cau : <>{cau.slice(0, i)}{mark(cau.slice(i, i + kw.length))}{cau.slice(i + kw.length)}</>}
      </div>
    </Safe>
  );
};

// 14. canh_bao
const CanhBao: React.FC<SP> = ({s, c}) => {
  const f = useCurrentFrame();
  const a = useSpring(0, 'nay');
  const manh = P(s).muc_do !== 'nhe';
  const shake = manh && f < 14 ? Math.sin(f * 2.2) * (14 - f) * 0.9 : 0;
  const red = '#EF4444';
  return (
    <Safe>
      <div style={{alignSelf: 'center', transform: `scale(${a}) translateX(${shake}px)`}}>
        <svg width="260" height="230" viewBox="0 0 100 88"><path d="M50 4 L96 84 L4 84 Z" fill={manh ? red : '#F59E0B'} stroke="#fff" strokeWidth="3" strokeLinejoin="round" /><text x="50" y="72" textAnchor="middle" fontSize="54" fontWeight="800" fill="#fff" fontFamily={FONT}>!</text></svg>
      </div>
      <WordsIn text={s.chu} kw={s.tu_khoa} c={{...c, nhan_noi_dung: manh ? red : c.nhan_noi_dung}} size={fitSize(s.chu, 100, 60, 12)} delay={6} />
    </Safe>
  );
};

// 15. dung_sai
const DungSai: React.FC<SP> = ({s, c}) => {
  const f = useCurrentFrame();
  const p = P(s);
  const t1 = ramp(f, 0, 10), strike = ramp(f, 10, 18), t2 = ramp(f, 16, 28);
  return (
    <Safe>
      <Card c={c} style={{opacity: t1 * (1 - 0.4 * strike)}}>
        <div style={{fontFamily: FONT, fontWeight: 700, fontSize: 38, color: '#EF4444'}}>✕ SAI</div>
        <div style={{position: 'relative', fontFamily: FONT, fontWeight: 800, fontSize: fitSize(p.sai || '', 64, 40, 16), color: c.chu}}>
          {p.sai || ''}<div style={{position: 'absolute', left: 0, top: '52%', height: 8, width: `${strike * 100}%`, background: '#EF4444', borderRadius: 4}} />
        </div>
      </Card>
      <Card c={c} style={{opacity: t2, transform: `translateY(${(1 - t2) * 50}px)`, borderLeft: `10px solid ${c.nhan_noi_dung}`}}>
        <div style={{fontFamily: FONT, fontWeight: 700, fontSize: 38, color: c.nhan_noi_dung}}>✓ ĐÚNG</div>
        <div style={{fontFamily: FONT, fontWeight: 800, fontSize: fitSize(p.dung || s.chu, 64, 40, 16), color: c.chu}}>{p.dung || s.chu}</div>
      </Card>
    </Safe>
  );
};

// 16. broll_chu_lon – B-roll Pixabay hoặc nền đồ hoạ khi thiếu
const Broll: React.FC<SP> = ({s, c}) => {
  const op = Number(P(s).lop_toi ?? 0.58);
  if (!s.broll_src) {   // thiếu B-roll (không có khoá Pixabay / không tìm được): nền đồ hoạ thường, chữ lớn
    return <Safe><WordsIn text={s.chu} kw={s.tu_khoa} c={c} size={fitSize(s.chu, 120, 70, 10)} /></Safe>;
  }
  return (
    <AbsoluteFill>
      {s.broll_src ? <OffthreadVideo src={src(s.broll_src)!} muted style={{width: '100%', height: '100%', objectFit: 'cover', filter: 'saturate(.9) contrast(1.05)'}} /> :
        <AbsoluteFill style={{background: `radial-gradient(circle at 30% 30%, ${c.be_mat}, ${c.nen})`}} />}
      <AbsoluteFill style={{background: `linear-gradient(180deg, rgba(0,0,0,${op * 0.6}) 0%, rgba(0,0,0,${op}) 45%, rgba(0,0,0,${op * 0.9}) 100%)`}} />
      <Safe><WordsIn text={s.chu} kw={s.tu_khoa} c={{...c, chu: '#FFFFFF'}} size={fitSize(s.chu, 120, 70, 10)} /></Safe>
    </AbsoluteFill>
  );
};

// 17. san_pham_hero (CN)
const SanPham: React.FC<SP> = ({s, c}) => {
  const a = useSpring(0), b = useSpring(10, 'nay');
  const p = P(s);
  return (
    <Safe>
      <div style={{alignSelf: 'center', width: 620, height: 560, borderRadius: 40, background: '#FFFFFF', overflow: 'hidden', transform: `scale(${0.8 + 0.2 * a})`, opacity: a, boxShadow: '0 30px 70px rgba(0,0,0,.25)', display: 'flex', alignItems: 'center', justifyContent: 'center'}}>
        {s.anh_src ? <Img src={src(s.anh_src)!} style={{width: '100%', height: '100%', objectFit: 'contain'}} /> :
          <div style={{fontFamily: FONT, fontWeight: 800, fontSize: 52, color: '#334155', textAlign: 'center', padding: 40}}>{p.ten || 'Sản phẩm'}</div>}
      </div>
      <div style={{textAlign: 'center', transform: `scale(${b})`}}>
        {p.gia ? <Pill bg={c.nhan_kenh} fg="#FFFFFF" size={56}>{p.gia}</Pill> : null}
        {p.tai_ngay ? <div style={{fontFamily: FONT, fontWeight: 500, fontSize: 32, color: c.chu_phu, marginTop: 10}}>giá tại ngày {p.tai_ngay}</div> : null}
      </div>
      <WordsIn text={s.chu} kw={s.tu_khoa} c={c} size={fitSize(s.chu, 84, 52, 14)} delay={8} />
    </Safe>
  );
};

// 18. thong_so_san_pham (CN)
const ThongSo: React.FC<SP> = ({s, c}) => {
  const f = useCurrentFrame();
  const p = P(s);
  const dong: {nhan: string; gia_tri: string}[] = (p.dong || []).slice(0, 4);
  return (
    <Safe>
      <WordsIn text={s.chu} kw={s.tu_khoa} c={c} size={fitSize(s.chu, 80, 52, 14)} />
      <Card c={c} style={{padding: '20px 40px'}}>
        {dong.map((d, i) => {
          const t = ramp(f, 6 + i * 5, 16 + i * 5);
          return <div key={i} style={{display: 'flex', justifyContent: 'space-between', gap: 20, padding: '22px 0', borderBottom: i < dong.length - 1 ? `2px solid ${c.chu_phu}33` : 'none', opacity: t, fontFamily: FONT, fontSize: 44}}>
            <span style={{color: c.chu_phu, fontWeight: 500}}>{d.nhan}</span><span style={{color: c.chu, fontWeight: 800, textAlign: 'right'}}>{d.gia_tri}</span></div>;
        })}
      </Card>
      {p.tai_ngay ? <div style={{fontFamily: FONT, fontSize: 32, color: c.chu_phu, textAlign: 'center'}}>Thông tin trang bán tại ngày {p.tai_ngay}</div> : null}
    </Safe>
  );
};

// 19. ban_do_vn – bản đồ đã duyệt + 2 nhãn bắt buộc vẽ bằng code
export const MAP = {lon0: 101.0, lon1: 118.5, lat0: 7.0, lat1: 24.0, w: 760, h: 960};
export const proj = (lon: number, lat: number) => [((lon - MAP.lon0) / (MAP.lon1 - MAP.lon0)) * MAP.w, ((MAP.lat1 - lat) / (MAP.lat1 - MAP.lat0)) * MAP.h];
export const NHAN_BAT_BUOC = ['QĐ. Hoàng Sa (Việt Nam)', 'QĐ. Trường Sa (Việt Nam)'];
const BanDo: React.FC<SP> = ({s, c, mapSrc}) => {
  const f = useCurrentFrame();
  const t = ramp(f, 0, 14);
  const diem: {ten: string; lat: number; lon: number}[] = P(s).diem || [];
  const [hx, hy] = proj(112.0, 16.5);
  const [tx, ty] = proj(114.3, 10.0);
  return (
    <AbsoluteFill>
      <div style={{position: 'absolute', left: 160, top: 290, width: MAP.w, height: MAP.h, opacity: t, transform: 'scale(0.78)', transformOrigin: 'top center'}}>
        {mapSrc ? <Img src={src(mapSrc)!} style={{position: 'absolute', inset: 0, width: MAP.w, height: MAP.h}} /> : null}
        {/* tệp bản đồ đã duyệt đã có sẵn 2 nhãn; thiếu tệp thì vẽ nhãn bằng code */}
        {(mapSrc ? [] : [[hx, hy, NHAN_BAT_BUOC[0]], [tx, ty, NHAN_BAT_BUOC[1]]]).map(([x, y, n], i) => (
          <div key={i} style={{position: 'absolute', left: Number(x) - 300, top: Number(y) + 26, width: 330, textAlign: 'center', fontFamily: FONT, fontWeight: 700, fontSize: 30, lineHeight: 1.15, color: c.chu, textShadow: `0 0 8px ${c.nen}`}}>{String(n)}</div>
        ))}
        {diem.map((d, i) => {
          const [x, y] = proj(d.lon, d.lat);
          const k = ramp(f, 10 + i * 5, 20 + i * 5);
          return <div key={i} style={{position: 'absolute', left: x - 16, top: y - 16, transform: `scale(${k})`}}>
            <div style={{width: 32, height: 32, borderRadius: 16, background: c.nhan_noi_dung, border: '4px solid #fff'}} />
            <div style={{position: 'absolute', left: 40, top: -6, whiteSpace: 'nowrap', fontFamily: FONT, fontWeight: 800, fontSize: 36, color: c.chu, textShadow: `0 0 8px ${c.nen}`}}>{d.ten}</div>
          </div>;
        })}
      </div>
      <div style={{position: 'absolute', left: SAFE.left, width: SAFE.right - SAFE.left, top: 985}}><WordsIn text={s.chu} kw={s.tu_khoa} c={c} size={56} /></div>
    </AbsoluteFill>
  );
};

// 20. cta_ket
const CTA: React.FC<SP> = ({s, c, kenh}) => {
  const a = useSpring(0, 'nay'), b = useSpring(10);
  const p = P(s);
  return (
    <Safe>
      <WordsIn text={s.chu} kw={s.tu_khoa} c={c} size={fitSize(s.chu, 104, 64, 12)} />
      <div style={{alignSelf: 'center', transform: `scale(${0.7 + 0.3 * a})`, opacity: a}}>
        <Pill bg={c.nhan_kenh} fg={kenh === 'cn' ? '#FFFFFF' : '#0B1220'} size={58} style={{padding: '26px 64px'}}>{p.hanh_dong || 'Lưu video này'}</Pill>
      </div>
      {p.tu_khoa_binh_luan && !String(p.hanh_dong || '').includes(p.tu_khoa_binh_luan) ? <div style={{textAlign: 'center', opacity: b, fontFamily: FONT, fontWeight: 700, fontSize: 44, color: c.chu}}>Bình luận: <span style={{color: c.nhan_noi_dung}}>{p.tu_khoa_binh_luan}</span></div> : null}
    </Safe>
  );
};

export const SCENES: Record<string, React.FC<SP>> = {
  hook_kinetic: HookKinetic, teaser_cai_moc: Teaser, headline_tin: Headline, the_so_lieu: SoLieu, bieu_do: BieuDo,
  so_sanh_chia_doi: SoSanh, quy_trinh_buoc: QuyTrinh, checklist_pop: Checklist, man_hinh_thao_tac: ManHinh, code_lenh: CodeLenh,
  so_do_khoi: SoDo, an_du_doi_thuong: AnDu, highlight_tu_khoa: Highlight, canh_bao: CanhBao, dung_sai: DungSai,
  broll_chu_lon: Broll, san_pham_hero: SanPham, thong_so_san_pham: ThongSo, ban_do_vn: BanDo, cta_ket: CTA,
};
