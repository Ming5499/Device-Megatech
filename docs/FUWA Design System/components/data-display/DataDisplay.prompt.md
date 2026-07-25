White surface primitives: generic `Card`, a `KpiCard` for dashboard metrics, hairline-row `Table` with hover, and a `DeviceStatusDot` for online/offline device state.

```jsx
<KpiCard label="Tổng nhân viên" value="42" sub="+2 tuần này" />
<Table columns={[{key:'name',label:'Nhân viên'},{key:'status',label:'Trạng thái'}]} rows={data} />
<DeviceStatusDot online label="ZKT-Main" />
```
