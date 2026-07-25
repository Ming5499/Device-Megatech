export interface InputProps { label?: string; placeholder?: string; value?: string; onChange?: (e: any) => void; type?: string; }
export interface SelectOption { value: string; label: string; }
export interface SelectProps { label?: string; value?: string; onChange?: (e: any) => void; options: SelectOption[]; }
export interface CheckboxProps { label?: string; checked?: boolean; onChange?: (e: any) => void; }
export interface DayChipProps { label: string; active?: boolean; onClick?: () => void; }
