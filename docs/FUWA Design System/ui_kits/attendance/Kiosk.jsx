function Kiosk(){
  const [now,setNow] = React.useState(new Date());
  const [code,setCode] = React.useState('');
  const [mode,setMode] = React.useState('idle');
  const [result,setResult] = React.useState({name:'',msg:''});
  React.useEffect(()=>{ const t=setInterval(()=>setNow(new Date()),1000); return ()=>clearInterval(t); },[]);
  const DEMO={'001':'Hoàng Nguyên','002':'Trần Thị Hương','003':'Lê Minh Cường'};
  function resolve(action){
    const name = DEMO[code.trim()];
    if(!name){ setMode('fail'); } else {
      const time = now.toTimeString().slice(0,5);
      setMode('success'); setResult({name, msg:(action==='in'?'Chấm công vào lúc ':'Chấm công ra lúc ')+time});
    }
    setTimeout(()=>{ setMode('idle'); setCode(''); },2500);
  }
  const pad = n=>String(n).padStart(2,'0');
  const clock = pad(now.getHours())+':'+pad(now.getMinutes())+':'+pad(now.getSeconds());
  const weekdays=['Chủ Nhật','Thứ Hai','Thứ Ba','Thứ Tư','Thứ Năm','Thứ Sáu','Thứ Bảy'];
  const dateLabel = weekdays[now.getDay()]+', '+pad(now.getDate())+'/'+pad(now.getMonth()+1)+'/'+now.getFullYear();
  let faceBg='#111A2C', faceBorder='#253046', faceColor='#4B5563';
  if(mode==='success'){ faceBg='#0F2A1B'; faceBorder='var(--color-success)'; faceColor='var(--color-success)'; }
  if(mode==='fail'){ faceBg='#2A1414'; faceBorder='var(--color-danger)'; faceColor='var(--color-danger)'; }
  return (
    <div style={{minHeight:'100%',background:'#0B1220',color:'#fff',display:'flex',flexDirection:'column',alignItems:'center',justifyContent:'center',padding:32,borderRadius:'var(--radius-2xl)'}}>
      <div style={{width:'100%',maxWidth:460,textAlign:'center'}}>
        <div style={{display:'flex',alignItems:'center',justifyContent:'center',gap:10,marginBottom:6}}>
          <div style={{width:34,height:34,borderRadius:'var(--radius-lg)',background:'var(--color-primary)',display:'flex',alignItems:'center',justifyContent:'center',fontWeight:800,fontFamily:'var(--font-display)'}}>F</div>
          <div style={{fontSize:16,fontWeight:700,color:'#B9C2D6'}}>FUWA · Kiosk chấm công</div>
        </div>
        <div style={{fontSize:52,fontWeight:800,letterSpacing:1,margin:'20px 0 2px',fontFamily:'var(--font-display)'}}>{clock}</div>
        <div style={{fontSize:15,color:'#8A93A6',marginBottom:28}}>{dateLabel}</div>
        <div style={{width:190,height:190,borderRadius:'50%',margin:'0 auto 24px',background:faceBg,border:'4px solid '+faceBorder,display:'flex',alignItems:'center',justifyContent:'center',transition:'all .2s'}}>
          <i data-lucide="user-round" style={{width:70,height:70,color:faceColor}}></i>
        </div>
        {mode==='idle' && (<>
          <div style={{fontSize:14,color:'#B9C2D6',marginBottom:16}}>Nhập mã nhân viên hoặc quét thẻ / khuôn mặt</div>
          <input value={code} onChange={e=>setCode(e.target.value)} placeholder="Mã nhân viên, VD: 003" style={{width:'100%',padding:'13px 16px',fontSize:15,textAlign:'center',borderRadius:'var(--radius-xl)',border:'1px solid #253046',background:'#111A2C',color:'#fff',marginBottom:14,boxSizing:'border-box'}} />
          <div style={{display:'grid',gridTemplateColumns:'1fr 1fr',gap:12}}>
            <button onClick={()=>resolve('in')} style={{padding:15,background:'var(--color-success)',color:'#fff',border:'none',borderRadius:'var(--radius-xl)',fontWeight:700,fontSize:15,cursor:'pointer'}}>Chấm công VÀO</button>
            <button onClick={()=>resolve('out')} style={{padding:15,background:'var(--color-primary)',color:'#fff',border:'none',borderRadius:'var(--radius-xl)',fontWeight:700,fontSize:15,cursor:'pointer'}}>Chấm công RA</button>
          </div>
        </>)}
        {mode==='success' && (<div><div style={{fontSize:19,fontWeight:800,color:'var(--color-success)',marginBottom:6}}>✓ {result.name}</div><div style={{fontSize:13.5,color:'#B9C2D6'}}>{result.msg}</div></div>)}
        {mode==='fail' && (<div><div style={{fontSize:19,fontWeight:800,color:'var(--color-danger)',marginBottom:6}}>✕ Không nhận diện được</div><div style={{fontSize:13.5,color:'#B9C2D6'}}>Vui lòng thử lại hoặc liên hệ HR</div></div>)}
      </div>
    </div>
  );
}
window.Kiosk = Kiosk;
