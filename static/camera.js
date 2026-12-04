document.querySelectorAll('.scanner').forEach(panel => {
  const get = s => panel.querySelector(s);
  const video = get('video'), canvas = document.createElement('canvas');
  const start = get('.start'), stop = get('.stop'), feedback = get('.feedback');
  const enroll = panel.dataset.mode === 'capture';
  const consent = enroll ? document.querySelector('[name=consent]') : null;
  let cycle = 0, timer, controller;
  function close() {
    ++cycle;
    clearTimeout(timer);
    controller?.abort();
    video.srcObject?.getTracks().forEach(t => t.stop());
    video.srcObject = null;
    video.hidden = stop.hidden = true;
    start.hidden = start.disabled = false;
  }
  async function send(body, signal) {
    body.append('token', panel.dataset.token);
    if (enroll) body.append('student',panel.dataset.student);
    const response = await fetch(enroll ? '/capture' : '/recognize', {method:'POST',body,signal});
    if (!response.ok || response.redirected) throw Error();
    return response.json();
  }
  async function scan(id) {
    if (id !== cycle) return;
    try {
      if (enroll && !consent.checked) {close();feedback.textContent='Confirm consent to collect samples.';return;}
      if (video.readyState >= 2 && video.videoWidth) {
        canvas.width = Math.min(800,video.videoWidth);
        canvas.height = Math.round(canvas.width * video.videoHeight/video.videoWidth);
        canvas.getContext('2d').drawImage(video,0,0,canvas.width,canvas.height);
        const photo = await new Promise(resolve => canvas.toBlob(resolve,'image/jpeg',.91));
        if (id !== cycle) return;
        const body = new FormData();
        body.append('frame',photo,'frame.jpg');
        if (enroll) body.append('consent','yes');
        if (panel.dataset.mid) body.append('meeting',panel.dataset.mid);
        controller = new AbortController();
        const data = await send(body,controller.signal);
        if (id !== cycle) return;
        feedback.textContent = data.message;
        if (data.student) {
          document.querySelector('#record-'+data.student).classList.add('present');
          document.querySelector('#record-'+data.student).textContent = 'Present · '+data.stamp;
          get('.result').textContent = data.message;
        }
        if (enroll && data.count !== undefined) {
          get('.count').textContent = data.count+' / 10';
          if (data.saved !== undefined) {
            document.querySelector('#saved-count').textContent=data.saved;
            panel.dataset.saved=String(data.saved);
            start.textContent='Capture 10 more';
            close();
            return;
          }
        }
      }
      timer=setTimeout(() => scan(id),enroll ? 450 : 400);
    } catch {
      if (id !== cycle) return;
      close();feedback.textContent='The scan was interrupted. Refresh the page and restart the camera.';
    }
  }
  start.onclick = async () => {
    if (enroll && !consent.checked) {feedback.textContent='Please confirm student consent first.';return;}
    if (enroll && Number(panel.dataset.saved)>0 && !window.confirm('The previous photos will be deleted if you capture more new photos.')) return;
    if (enroll && Number(panel.dataset.saved)>0) {
      try {
        const body=new FormData();body.append('replace','yes');
        const data=await send(body);
        panel.dataset.saved='0';
        document.querySelector('#saved-count').textContent='0';
        feedback.textContent=data.message;
      } catch {feedback.textContent='Previous photos could not be replaced. Refresh and try again.';return;}
    }
    const id = ++cycle;
    start.disabled = true;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({video:{width:{ideal:800}},audio:false});
      if (id !== cycle) {stream.getTracks().forEach(t => t.stop());return;}
      video.srcObject=stream;await video.play();
      if (id !== cycle) return;
      if (!enroll && panel.dataset.mode==='live') {
        const params=new URLSearchParams({course:panel.dataset.course,period:panel.dataset.period,action:'start',token:panel.dataset.token});
        const response=await fetch('/teacher',{method:'POST',body:params});
        if (!response.ok) throw Error();
        panel.dataset.mid=(await response.json()).meeting;
        document.querySelector('#finish').hidden=false;
        document.querySelectorAll('.status:not(.present)').forEach(el => el.textContent='Pending');
      }
      video.hidden=stop.hidden=false;start.hidden=true;
      feedback.textContent='Look toward the camera in good light.';
      scan(id);
    } catch {
      close();feedback.textContent='Allow camera access in your browser and close other camera apps. Open SmartVision on localhost.';
    }
  };
  stop.onclick=() => {close();feedback.textContent='Camera stopped.';};
  window.addEventListener('pagehide',close);
});
