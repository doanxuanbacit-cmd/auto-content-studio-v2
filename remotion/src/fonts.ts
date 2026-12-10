import {loadFont} from '@remotion/fonts';
import {staticFile, delayRender, continueRender} from 'remotion';
export const FONT = 'Be Vietnam Pro';
export const MONO = 'JetBrains Mono';
const h = delayRender('font');
Promise.all([
  loadFont({family: FONT, url: staticFile('fonts/BeVietnamPro-Medium.ttf'), weight: '500'}),
  loadFont({family: FONT, url: staticFile('fonts/BeVietnamPro-Bold.ttf'), weight: '700'}),
  loadFont({family: FONT, url: staticFile('fonts/BeVietnamPro-ExtraBold.ttf'), weight: '800'}),
  loadFont({family: MONO, url: staticFile('fonts/JetBrainsMono.ttf'), weight: '100 900'}),
]).then(() => continueRender(h)).catch((e) => { console.error('Lỗi nạp font', e); continueRender(h); });
