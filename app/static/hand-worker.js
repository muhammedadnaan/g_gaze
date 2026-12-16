// Classic worker so MediaPipe can load the bundled WASM glue via importScripts.
let model;
async function initialize() {
  const {FilesetResolver, HandLandmarker} = await import('./vendor/mediapipe/vision_bundle.mjs');
  const files = await FilesetResolver.forVisionTasks('/static/vendor/mediapipe/wasm');
  model = await HandLandmarker.createFromOptions(files, {
    baseOptions: {modelAssetPath:'/static/models/hand_landmarker.task', delegate:'CPU'},
    runningMode:'VIDEO', numHands:1, minHandDetectionConfidence:.6,
    minHandPresenceConfidence:.6, minTrackingConfidence:.6
  });
  postMessage({ready:true});
}
onmessage = ({data}) => {
  try {
    const result = model.detectForVideo(data.frame, data.time);
    postMessage({hand:result.landmarks[0], world:result.worldLandmarks[0]});
  } catch (error) {
    postMessage({error:String(error)});
  } finally {
    data.frame.close();
  }
};
initialize().catch(error=>postMessage({error:String(error)}));
