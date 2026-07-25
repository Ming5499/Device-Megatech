function Employees(){
  const { Button, Input, Select, Modal, Badge } = window.FUWADesignSystem_a6529e;
  const { EMPLOYEES, DEPARTMENTS } = window.FUWA_DATA;
  const [open,setOpen] = React.useState(false);
  return (
    <div>
      <div style={{display:'flex',justifyContent:'space-between',alignItems:'center',marginBottom:18}}>
        <div style={{fontSize:'var(--text-heading-lg)',fontWeight:800,fontFamily:'var(--font-display)'}}>Nhân viên</div>
        <Button variant="primary" onClick={()=>setOpen(true)}>+ Thêm nhân viên</Button>
      </div>
      <div style={{background:'#fff',border:'1px solid var(--border-default)',borderRadius:'var(--radius-xl)',padding:'18px 20px',marginBottom:16,boxShadow:'var(--shadow-sm)'}}>
        <div style={{fontSize:12.5,fontWeight:700,color:'var(--text-tertiary)',marginBottom:10}}>BỘ LỌC</div>
        <div style={{display:'grid',gridTemplateColumns:'1.4fr 1fr 1fr',gap:14}}>
          <Input label="Tìm kiếm" placeholder="Tên, chức danh..." />
          <Select label="Phòng ban" value="all" onChange={()=>{}} options={[{value:'all',label:'Tất cả'},...DEPARTMENTS.map(d=>({value:d.id,label:d.name}))]} />
          <Select label="Vai trò" value="all" onChange={()=>{}} options={[{value:'all',label:'Tất cả'},{value:'HR',label:'HR'},{value:'EMPLOYEE',label:'Employee'}]} />
        </div>
      </div>
      <div style={{background:'#fff',border:'1px solid var(--border-default)',borderRadius:'var(--radius-xl)',overflow:'hidden',boxShadow:'var(--shadow-sm)'}}>
        <div style={{display:'grid',gridTemplateColumns:'1.4fr 1fr 1fr 1.4fr 0.8fr 1fr',padding:'12px 20px',fontSize:12,fontWeight:700,color:'var(--text-tertiary)',borderBottom:'1px solid var(--bg-surface-sunken)'}}>
          <div>Họ tên</div><div>Phòng ban</div><div>Ca</div><div>Chức danh</div><div>Remote</div><div>Vai trò</div>
        </div>
        {EMPLOYEES.map((em,i)=>(
          <div key={em.id} style={{display:'grid',gridTemplateColumns:'1.4fr 1fr 1fr 1.4fr 0.8fr 1fr',padding:'12px 20px',fontSize:13.5,alignItems:'center',borderBottom:i<EMPLOYEES.length-1?'1px solid var(--bg-surface-sunken)':'none'}}>
            <div style={{fontWeight:600}}>{em.name}</div>
            <div style={{color:'var(--text-secondary)'}}>{em.dept}</div>
            <div style={{color:'var(--text-secondary)'}}>{em.shift}</div>
            <div style={{color:'var(--text-secondary)'}}>{em.title}</div>
            <div>{em.remote?<span style={{color:'var(--color-primary)',fontWeight:600}}>Có</span>:<span style={{color:'var(--text-tertiary)'}}>—</span>}</div>
            <div><Badge tone={em.role==='DIRECTOR'?'info':em.role==='HR'?'warning':'neutral'}>{em.role}</Badge></div>
          </div>
        ))}
      </div>
      <Modal open={open} title="Thêm nhân viên" onClose={()=>setOpen(false)} footer={<><Button variant="secondary" onClick={()=>setOpen(false)}>Huỷ</Button><Button variant="primary" onClick={()=>setOpen(false)}>Lưu</Button></>}>
        <div style={{display:'grid',gridTemplateColumns:'1fr 1fr',gap:14,minWidth:400}}>
          <Input label="Họ tên" placeholder="Nguyễn Văn A" />
          <Input label="Mã nhân viên (Device ID)" placeholder="007" />
          <Input label="Số thẻ / Fingerprint ID" placeholder="RFID-00742" />
          <Select label="Phòng ban" value="it" onChange={()=>{}} options={DEPARTMENTS.map(d=>({value:d.id,label:d.name}))} />
        </div>
      </Modal>
    </div>
  );
}
window.Employees = Employees;
