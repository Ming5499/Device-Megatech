Text input, select dropdown, checkbox, and weekday chip toggle — the console's core form primitives, 8px radius fields with green focus ring.

```jsx
<Input label="Tên thiết bị" placeholder="ZKT-Main" value={v} onChange={set} />
<Select label="Phòng ban" options={depts} value={v} onChange={set} />
<Checkbox label="Ca mặc định" checked={c} onChange={set} />
<DayChip label="T2" active onClick={toggle} />
```
