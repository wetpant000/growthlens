import SearchBox from '../components/SearchBox.jsx'
import { Card, StockRow } from '../components/ui.jsx'

// A few well-known stocks to start from
const POPULAR = [
  ['RELIANCE', 'Reliance Industries'], ['TCS', 'Tata Consultancy Services'], ['HDFCBANK', 'HDFC Bank'],
  ['INFY', 'Infosys'], ['ICICIBANK', 'ICICI Bank'], ['SBIN', 'State Bank of India'],
  ['BHARTIARTL', 'Bharti Airtel'], ['ITC', 'ITC'],
]

export default function Search() {
  return (
    <div className="narrow">
      <h1 className="page-title">Search</h1>
      <SearchBox autoFocus />
      <Card title="Popular on NSE">
        <ul className="list">
          {POPULAR.map(([s, n]) => <StockRow key={s} symbol={s} name={n} />)}
        </ul>
      </Card>
    </div>
  )
}
