export interface NavItem { id: string; label: string; icon?: string; }
export interface SidebarNavProps { items: NavItem[]; activeId: string; onSelect?: (id: string) => void; companyName?: string; userLine?: string; }
export interface Tab { id: string; label: string; }
export interface PillTabsProps { tabs: Tab[]; activeId: string; onSelect?: (id: string) => void; }
