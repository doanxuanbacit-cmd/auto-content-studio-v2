export type BangMau = {chu_de?: string; nen: string; be_mat: string; chu: string; chu_phu: string; nhan_noi_dung: string; nhan_kenh: string};
export type Shot = {
  vai_tro: string; from: number; dur: number; chu: string; tu_khoa?: string; bien_the?: string;
  chuyen_canh?: string; tham_so?: Record<string, any>; broll_src?: string | null; anh_src?: string | null;
};
export type Word = {text: string; start: number; end: number; kw?: boolean};
export type Props = {
  kenh: 'bma' | 'cn'; fps: number; width: number; height: number; total_frames: number;
  bang_mau: BangMau;
  lop_phu: {phu_de_karaoke?: boolean; khung_founder?: boolean; thanh_tien_trinh?: boolean; nhan_tiep_thi?: boolean; nhan_ai?: boolean};
  founder_src?: string | null; map_src?: string | null; audio_src?: string | null;
  shots: Shot[]; words: Word[]; tu_khoa_all?: string[];
};
export const demoProps: Props = {
  kenh: 'bma', fps: 30, width: 1080, height: 1920, total_frames: 150,
  bang_mau: {nen: '#0B1220', be_mat: '#16213A', chu: '#F8FAFC', chu_phu: '#94A3B8', nhan_noi_dung: '#FFC53D', nhan_kenh: '#00D9F5'},
  lop_phu: {phu_de_karaoke: true, khung_founder: false, thanh_tien_trinh: true, nhan_tiep_thi: false},
  shots: [{vai_tro: 'hook_kinetic', from: 0, dur: 150, chu: 'Xưởng video tự động', tu_khoa: 'tự động'}],
  words: [],
};
