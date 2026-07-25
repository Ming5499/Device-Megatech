Centered dialog with dim scrim, used for the employee/device/shift add-edit forms and the GPS/explanation workflows.

```jsx
<Modal open={open} title="Thêm nhân viên" onClose={close} footer={<><Button variant="secondary" onClick={close}>Huỷ</Button><Button variant="primary" onClick={save}>Lưu</Button></>}>
  <Input label="Họ tên" />
</Modal>
```
