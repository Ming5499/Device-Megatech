function Card({ children, className = '' }) {
  return <div className={`bg-surface border border-line rounded-xl p-5 shadow-sm font-body ${className}`}>{children}</div>;
}

export default Card;
