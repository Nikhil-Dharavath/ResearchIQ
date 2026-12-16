
function StatCard({ title, value, description, icon: Icon }) {
  return (
    <div className="stat-card">
      <div className="stat-card-header">
        <span>{title}</span>
        {Icon && (
          <div className="stat-icon">
            <Icon size={19} />
          </div>
        )}
      </div>

      <h2>{value}</h2>

      <small>{description}</small>
    </div>
  )
}

export default StatCard
