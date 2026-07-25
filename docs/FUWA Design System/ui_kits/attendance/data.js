const DEPARTMENTS=[{id:'sale',name:'Kinh doanh'},{id:'it',name:'Công nghệ'},{id:'marketing',name:'Marketing'},{id:'nhansu',name:'Nhân sự'}];
const SHIFTS=[{id:'s1',name:'Ca hành chính',range:'08:30–18:30',count:9},{id:'s2',name:'Ca sáng',range:'08:30–12:00',count:2},{id:'s3',name:'Ca chiều',range:'13:30–18:30',count:2},{id:'s4',name:'Ca tối',range:'20:00–08:00',count:1}];
const EMPLOYEES=[
{id:'e1',name:'Hoàng Nguyên',dept:'Ban giám đốc',shift:'Ca hành chính',title:'Giám đốc điều hành',role:'DIRECTOR',remote:true,initials:'HN'},
{id:'e2',name:'Trần Thị Hương',dept:'Nhân sự',shift:'Ca hành chính',title:'Trưởng phòng Nhân sự',role:'HR',remote:false,initials:'TH'},
{id:'e3',name:'Lê Minh Cường',dept:'Kinh doanh',shift:'Ca sáng',title:'Trưởng nhóm Sales',role:'EMPLOYEE',remote:false,initials:'LC'},
{id:'e4',name:'Lý Thị Kim',dept:'Kinh doanh',shift:'Ca chiều',title:'Chuyên viên CSKH',role:'EMPLOYEE',remote:false,initials:'LK'},
{id:'e5',name:'Vũ Thị Phương',dept:'Công nghệ',shift:'Ca hành chính',title:'Frontend Developer',role:'EMPLOYEE',remote:false,initials:'VP'},
{id:'e6',name:'Đặng Quốc Giang',dept:'Công nghệ',shift:'Ca tối',title:'DevOps Engineer',role:'EMPLOYEE',remote:false,initials:'ĐG'},
{id:'e7',name:'Phạm Thu Dung',dept:'Marketing',shift:'Ca hành chính',title:'Chuyên viên Marketing',role:'EMPLOYEE',remote:false,initials:'PD'},
];
const ATTENDANCE_TODAY=[
{initials:'HN',name:'Hoàng Nguyên',dept:'Ban giám đốc',checkin:'08:20',status:'ontime'},
{initials:'TH',name:'Trần Thị Hương',dept:'Nhân sự',checkin:'08:32',status:'late'},
{initials:'LC',name:'Lê Minh Cường',dept:'Kinh doanh',checkin:'08:31',status:'ontime'},
{initials:'LK',name:'Lý Thị Kim',dept:'Kinh doanh',checkin:'13:35',status:'late'},
{initials:'VP',name:'Vũ Thị Phương',dept:'Công nghệ',checkin:'08:41',status:'late'},
{initials:'ĐG',name:'Đặng Quốc Giang',dept:'Công nghệ',checkin:'20:05',status:'ontime'},
];
const STATUS_META={ontime:{label:'Đúng giờ',tone:'success'},late:{label:'Muộn',tone:'warning'},absent:{label:'Vắng',tone:'danger'},incomplete:{label:'Chưa hoàn tất',tone:'neutral'},manual:{label:'Chấm tay',tone:'info'}};
const DEVICES=[
{id:'dv1',name:'ZKT-Main',type:'Attendance Machine',ip:'192.168.1.20',port:'4370',online:true,firmware:'2.3.1',lastSync:'10/06/2026 08:15'},
{id:'dv2',name:'ZKT-Gate',type:'Face Camera',ip:'192.168.1.21',port:'4370',online:false,firmware:'2.1.0',lastSync:'09/06/2026 18:40'},
{id:'dv3',name:'SenseFace-01',type:'AI Camera',ip:'192.168.1.22',port:'8000',online:true,firmware:'3.0.2',lastSync:'10/06/2026 09:15'},
];
const DEVICE_LOGS=[
{time:'09:10',employee:'Hoàng Nguyên',event:'Face Success',device:'ZKT-Main',ok:true},
{time:'09:11',employee:'Trần Thị Hương',event:'Card Swipe',device:'ZKT-Gate',ok:true},
{time:'09:15',employee:'—',event:'Unknown Face',device:'SenseFace-01',ok:false},
];
window.FUWA_DATA={DEPARTMENTS,SHIFTS,EMPLOYEES,ATTENDANCE_TODAY,STATUS_META,DEVICES,DEVICE_LOGS};
