class PCMCapture extends AudioWorkletProcessor {
  constructor(){super();this.samples=new Int16Array(1600);this.offset=0;this.phase=0;}
  process(inputs){const channel=inputs[0]?.[0];if(channel){for(const value of channel){this.phase+=16000/sampleRate;if(this.phase<1)continue;this.phase-=1;this.samples[this.offset++]=Math.round(Math.max(-1,Math.min(1,value))*32767);if(this.offset===1600){this.port.postMessage(this.samples.buffer);this.samples=new Int16Array(1600);this.offset=0;}}}return true;}
}
registerProcessor('pcm-capture',PCMCapture);
