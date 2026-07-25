Fixed 264px left sidebar with Lucide icons + active tint state, and a pill sub-tab switcher (used for Devices/Reports sub-sections).

```jsx
<SidebarNav items={[{id:'dash',label:'Tổng quan',icon:'layout-grid'}]} activeId="dash" onSelect={setTab} companyName="Công ty CP Fuwa" userLine="Hoàng Nguyên · Director" />
<PillTabs tabs={[{id:'list',label:'Device List'}]} activeId="list" onSelect={setSub} />
```
Requires Lucide's `createIcons()` to be called after mount for icon glyphs to render (`icon` is a Lucide name string).
