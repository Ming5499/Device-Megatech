import Card from './Card';

function KpiCard({ label, value, sub, colorClassName = 'text-ink-800' }) {
  return (
    <Card>
      <div className="text-[12.5px] font-semibold text-ink-400">{label}</div>
      <div className={`text-[28px] font-extrabold font-display mt-2 ${colorClassName}`}>{value}</div>
      {sub && <div className="text-xs text-ink-400 mt-1">{sub}</div>}
    </Card>
  );
}

export default KpiCard;
