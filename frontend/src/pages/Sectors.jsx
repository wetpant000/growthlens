import { useApi } from '../api'
import { Card, SectorGrid, Status } from '../components/ui.jsx'

export default function Sectors() {
  const sectors = useApi('/api/sectors', 60_000)
  return (
    <div className="narrow">
      <h1 className="page-title">Sectors</h1>
      <Card right={<span className="muted small">NSE sector indices · tap one to see its stocks</span>} title="Today">
        <Status loading={sectors.loading} error={sectors.error}><SectorGrid sectors={sectors.data} /></Status>
      </Card>
    </div>
  )
}
