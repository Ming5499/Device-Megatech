function Dashboard(){
  const { KpiCard, Table, Badge } = window.FUWADesignSystem_a6529e;
  const { ATTENDANCE_TODAY, STATUS_META, SHIFTS, DEPARTMENTS } = window.FUWA_DATA;
  const deptDist = DEPARTMENTS.map((d,i)=>({...d,count:[2,3,1,1][i],pct:[35,30,20,15][i]}));
  return (
    <div>
      <div style={{marginBottom:22}}>
        <div style={{fontSize:'var(--text-heading-lg)',fontWeight:800,fontFamily:'var(--font-display)'}}>Tổng quan</div>
        <div style={{fontSize:13,color:'var(--text-tertiary)',marginTop:2}}>Thứ Tư, 10/06/2026</div>
      </div>
      <div style={{display:'grid',gridTemplateColumns:'repeat(4,1fr)',gap:16,marginBottom:22}}>
        <KpiCard label="Tổng nhân viên" value="42" sub="+2 tuần này" color="var(--color-primary)" />
        <KpiCard label="Đúng giờ hôm nay" value="31" sub="74%" color="var(--color-success)" />
        <KpiCard label="Đi muộn hôm nay" value="9" sub="21%" color="var(--yellow-700)" />
        <KpiCard label="Làm remote hôm nay" value="3" sub="7%" color="var(--text-secondary)" />
      </div>
      <div style={{display:'grid',gridTemplateColumns:'1.4fr 1fr',gap:16,marginBottom:16,alignItems:'start'}}>
        <div style={{background:'#fff',border:'1px solid var(--border-default)',borderRadius:'var(--radius-xl)',padding:20,boxShadow:'var(--shadow-sm)'}}>
          <div style={{display:'flex',justifyContent:'space-between',marginBottom:14}}>
            <div style={{fontSize:'var(--text-heading-sm)',fontWeight:700,fontFamily:'var(--font-display)'}}>Chấm công hôm nay</div>
            <div style={{fontSize:12.5,color:'var(--color-primary)',fontWeight:600,cursor:'pointer'}}>Xem tất cả →</div>
          </div>
          {ATTENDANCE_TODAY.map((r,i)=>(
            <div key={i} style={{display:'flex',alignItems:'center',gap:12,padding:'9px 0',borderBottom:i<ATTENDANCE_TODAY.length-1?'1px solid var(--bg-surface-sunken)':'none'}}>
              <div style={{width:32,height:32,borderRadius:'50%',background:'var(--color-primary-tint-strong)',color:'var(--color-primary)',fontWeight:700,fontSize:12.5,display:'flex',alignItems:'center',justifyContent:'center',flexShrink:0}}>{r.initials}</div>
              <div style={{flex:1,minWidth:0}}>
                <div style={{fontWeight:600,fontSize:13.5}}>{r.name}</div>
                <div style={{fontSize:12,color:'var(--text-tertiary)'}}>{r.dept}</div>
              </div>
              <div style={{fontSize:13,color:'var(--text-secondary)',width:56,textAlign:'right'}}>{r.checkin}</div>
              <Badge tone={STATUS_META[r.status].tone}>{STATUS_META[r.status].label}</Badge>
            </div>
          ))}
        </div>
        <div style={{background:'#fff',border:'1px solid var(--border-default)',borderRadius:'var(--radius-xl)',padding:20,boxShadow:'var(--shadow-sm)'}}>
          <div style={{fontSize:'var(--text-heading-sm)',fontWeight:700,marginBottom:14,fontFamily:'var(--font-display)'}}>Nhân sự theo phòng ban</div>
          {deptDist.map(d=>(
            <div key={d.id} style={{marginBottom:14}}>
              <div style={{display:'flex',justifyContent:'space-between',fontSize:13,marginBottom:6}}><span style={{fontWeight:600}}>{d.name}</span><span style={{color:'var(--text-tertiary)'}}>{d.count} người</span></div>
              <div style={{height:7,background:'var(--bg-surface-sunken)',borderRadius:'var(--radius-pill)',overflow:'hidden'}}><div style={{height:'100%',width:d.pct+'%',background:'var(--color-primary)',borderRadius:'var(--radius-pill)'}}></div></div>
            </div>
          ))}
        </div>
      </div>
      <div style={{background:'#fff',border:'1px solid var(--border-default)',borderRadius:'var(--radius-xl)',padding:20,boxShadow:'var(--shadow-sm)'}}>
        <div style={{fontSize:'var(--text-heading-sm)',fontWeight:700,marginBottom:14,fontFamily:'var(--font-display)'}}>Ca làm đang áp dụng</div>
        <div style={{display:'grid',gridTemplateColumns:'repeat(4,1fr)',gap:14}}>
          {SHIFTS.map(s=>(
            <div key={s.id} style={{border:'1px solid var(--bg-surface-sunken)',borderRadius:'var(--radius-lg)',padding:14}}>
              <div style={{fontWeight:700,fontSize:14}}>{s.name}</div>
              <div style={{fontSize:12.5,color:'var(--text-tertiary)',marginTop:4}}>{s.range}</div>
              <div style={{fontSize:12.5,color:'var(--color-primary)',fontWeight:600,marginTop:8}}>{s.count} nhân viên</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
window.Dashboard = Dashboard;
