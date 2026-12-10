import React from 'react';
import {Composition, Still} from 'remotion';
import {Video} from './Video';
import {demoProps, Props} from './types';

export const Root: React.FC = () => (
  <>
    <Composition id="Video" component={Video as any} durationInFrames={demoProps.total_frames} fps={30} width={1080} height={1920}
      defaultProps={demoProps}
      calculateMetadata={({props}) => ({durationInFrames: Math.max(30, (props as Props).total_frames), fps: (props as Props).fps || 30})} />
    <Still id="Anh" component={Video as any} width={1080} height={1920} defaultProps={demoProps} />
  </>
);
