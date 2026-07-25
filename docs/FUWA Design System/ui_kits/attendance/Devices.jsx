function Devices(){
  const { PillTabs, Button, DeviceStatusDot, ProgressBar } = window.FUWADesignSystem_a6529e;
  const { DEVICES, DEVICE_LOGS } = window.FUWA_DATA;
  const [sub,setSub] = React.useState('list');
  const offline = DEVICES.filter(d=>!d.online).length;
  return (
    <div>
      <div style={{display:'flex',justifyContent:'space-between',alignItems:'center',marginBottom:18}}>
        <div style={{fontSize:'var(--text-heading-lg)',fontWeight:800,fontFamily:'var(--font-display)'}}>Thiết bị</div>
        {offline>0 && <div style={{fontSize:12.5,color:'var(--color-danger)',fontWeight:600}}>{offline} thiết bị offline</div>}
      </div>
      <div style={{marginBottom:20}}><PillTabs tabs={[{id:'list',label:'Device List'},{id:'health',label:'Device Health'},{id:'logs',label:'Device Logs'}]} activeId={sub} onSelect={setSub} /></div>
      {sub==='list' && (
        <div style={{background:'#fff',border:'1px solid var(--border-default)',borderRadius:'var(--radius-xl)',overflow:'hidden',boxShadow:'var(--shadow-sm)'}}>
          <div style={{display:'grid',gridTemplateColumns:'1.3fr 1.2fr 1.3fr 0.9fr 1.2fr 1.2fr',padding:'12px 20px',fontSize:12,fontWeight:700,color:'var(--text-tertiary)',borderBottom:'1px solid var(--bg-surface-sunken)'}}>
            <div>Tên</div><div>Loại</div><div>IP:Port</div><div>Trạng thái</div><div>Đồng bộ cuối</div><div>Thao tác</div>
          </div>
          {DEVICES.map((d,i)=>(
            <div key={d.id} style={{display:'grid',gridTemplateColumns:'1.3fr 1.2fr 1.3fr 0.9fr 1.2fr 1.2fr',padding:'12px 20px',fontSize:13.5,alignItems:'center',borderBottom:i<DEVICES.length-1?'1px solid var(--bg-surface-sunken)':'none'}}>
              <div style={{fontWeight:600}}>{d.name}</div>
              <div style={{color:'var(--text-secondary)'}}>{d.type}</div>
              <div style={{color:'var(--text-secondary)',fontFamily:'var(--font-mono)',fontSize:12.5}}>{d.ip}:{d.port}</div>
              <div><DeviceStatusDot online={d.online} /></div>
              <div style={{color:'var(--text-tertiary)',fontSize:12.5}}>{d.lastSync}</div>
              <div style={{display:'flex',gap:6}}><Button variant="ghost" size="md">Đồng bộ</Button></div>
            </div>
          ))}
        </div>
      )}
      {sub==='health' && (
        <div style={{display:'grid',gridTemplateColumns:'repeat(3,1fr)',gap:16}}>
          {[{l:'Camera',v:98,c:'var(--color-success)'},{l:'Memory',v:65,c:'var(--color-primary)'},{l:'CPU',v:20,c:'var(--yellow-600)'}].map(m=>(
            <div key={m.l} style={{background:'#fff',border:'1px solid var(--border-default)',borderRadius:'var(--radius-xl)',padding:20,boxShadow:'var(--shadow-sm)'}}>
              <div style={{fontSize:12.5,color:'var(--text-tertiary)',fontWeight:600}}>{m.l}</div>
              <div style={{fontSize:26,fontWeight:800,marginTop:8,color:m.c,fontFamily:'var(--font-display)'}}>{m.v}%</div>
              <div style={{marginTop:10}}><ProgressBar value={m.v} tone="success" /></div>
            </div>
          ))}
        </div>
      )}
      {sub==='logs' && (
        <div style={{background:'#fff',border:'1px solid var(--border-default)',borderRadius:'var(--radius-xl)',overflow:'hidden',boxShadow:'var(--shadow-sm)'}}>
          <div style={{display:'grid',gridTemplateColumns:'0.7fr 1.3fr 1.3fr 1.2fr 0.9fr',padding:'12px 20px',fontSize:12,fontWeight:700,color:'var(--text-tertiary)',borderBottom:'1px solid var(--bg-surface-sunken)'}}>
            <div>Giờ</div><div>Nhân viên</div><div>Sự kiện</div><div>Thiết bị</div><div>Kết quả</div>
          </div>
          {DEVICE_LOGS.map((l,i)=>(
            <div key={i} style={{display:'grid',gridTemplateColumns:'0.7fr 1.3fr 1.3fr 1.2fr 0.9fr',padding:'12px 20px',fontSize:13.5,alignItems:'center',borderBottom:i<DEVICE_LOGS.length-1?'1px solid var(--bg-surface-sunken)':'none'}}>
              <div style={{color:'var(--text-secondary)'}}>{l.time}</div><div style={{fontWeight:600}}>{l.employee}</div><div style={{color:'var(--text-secondary)'}}>{l.event}</div><div style={{color:'var(--text-secondary)'}}>{l.device}</div>
              <div><span style={{padding:'3px 10px',borderRadius:'var(--radius-pill)',fontSize:12,fontWeight:600,background:l.ok?'var(--color-success-tint)':'var(--color-danger-tint)',color:l.ok?'#1B7A34':'var(--color-danger)'}}>{l.ok?'Thành công':'Thất bại'}</span></div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
window.Devices = Devices;
