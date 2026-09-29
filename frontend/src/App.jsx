import { useEffect, useMemo, useState } from 'react'
import { LineChart, Line, XAxis, YAxis, Tooltip, CartesianGrid, ResponsiveContainer } from 'recharts'
import * as api from './api.js'

const PARAMS = {
  SRP: [
    { k: 'spm', label: 'SPM', unit: 'strokes/min', min: 1, max: 12, step: 0.1, def: 5 },
    { k: 'stroke_length_m', label: 'Stroke Length', unit: 'm', min: 0.5, max: 5, step: 0.1, def: 2.5 },
  ],
  CSS: [
    { k: 'steam_rate_tph', label: 'Steam Rate', unit: 't/h', min: 1, max: 40, step: 0.5, def: 18 },
    { k: 'injection_duration_hr', label: 'Injection Duration', unit: 'hr', min: 1, max: 48, step: 1, def: 8 },
    { k: 'steam_temperature_C', label: 'Steam Temperature', unit: '°C', min: 100, max: 350, step: 5, def: 240 },
    { k: 'injection_pressure_MPa', label: 'Injection Pressure', unit: 'MPa', min: 0.5, max: 15, step: 0.1, def: 3.5 },
    { k: 'soak_duration_hr', label: 'Soak Duration', unit: 'hr', min: 1, max: 240, step: 1, def: 48 },
  ],
}
const defaults = (op) => Object.fromEntries(PARAMS[op].map((p) => [p.k, p.def]))
const pretty = (k) => k.replace(/_/g, ' ').replace(/\b(pct|bopd|bbl|kwh|sor|mpa|tph)\b/gi, (m) => m.toUpperCase())
const isScalar = (v) => ['number', 'string', 'boolean'].includes(typeof v)
const fmt = (v) => (typeof v === 'number' ? (Number.isInteger(v) ? v : +v.toFixed(2)) : String(v))
const tone = (s = '') => (/prod/i.test(s) ? 'ok' : /soak/i.test(s) ? 'warn' : /inject|steam/i.test(s) ? 'cyan' : 'mute')

function Badge({ children, t = 'mute' }) { return <span className={`badge ${t}`}>{children}</span> }

function Metric({ k, v }) {
  const risk = /risk/i.test(k)
  return (
    <div className="metric">
      <span className="ml">{pretty(k)}</span>
      {risk ? <Badge t={/high/i.test(v) ? 'bad' : /med/i.test(v) ? 'warn' : 'ok'}>{String(v)}</Badge> : <span className="mv">{fmt(v)}</span>}
    </div>
  )
}

function FieldMap({ wells, sel, onSelect }) {
  const box = useMemo(() => {
    const la = wells.map((w) => w.latitude), lo = wells.map((w) => w.longitude)
    return { la0: Math.min(...la), la1: Math.max(...la), lo0: Math.min(...lo), lo1: Math.max(...lo) }
  }, [wells])
  const pos = (w) => ({
    x: 80 + ((w.longitude - box.lo0) / (box.lo1 - box.lo0 || 1)) * 440,
    y: 220 - ((w.latitude - box.la0) / (box.la1 - box.la0 || 1)) * 160,
  })
  const count = (re) => wells.filter((w) => re.test(w.status)).length
  return (
    <div className="map">
      <svg viewBox="0 0 600 280" role="img" aria-label="Field overview map">
        {[...Array(11)].map((_, i) => <line key={'v' + i} x1={i * 60} y1="0" x2={i * 60} y2="280" className="grid" />)}
        {[...Array(6)].map((_, i) => <line key={'h' + i} x1="0" y1={i * 56} x2="600" y2={i * 56} className="grid" />)}
        {wells.map((w) => {
          const p = pos(w), on = w.well_id === sel
          return (
            <g key={w.well_id} transform={`translate(${p.x},${p.y})`} onClick={() => onSelect(w.well_id)} className="marker" tabIndex={0}
               onKeyDown={(e) => e.key === 'Enter' && onSelect(w.well_id)}>
              <circle r={on ? 20 : 13} className={`halo ${tone(w.status)}`} />
              <circle r="6" className={`dot ${tone(w.status)}`} />
              <text y="-26" textAnchor="middle" className="mlabel">{w.well_id}</text>
              <text y="30" textAnchor="middle" className="msub">{w.status}</text>
            </g>
          )
        })}
      </svg>
      <div className="overlay">WELLS {wells.length} · ACTIVE {count(/prod|inject/i)} · SOAK {count(/soak/i)}</div>
      <div className="synth">Synthetic field coordinates</div>
    </div>
  )
}

function TwinFlow({ op, params, detail }) {
  const stages = [
    ['Reservoir', detail && Object.entries(detail).find(([k, v]) => /press/i.test(k) && typeof v === 'number')],
    ['Wellbore', detail && Object.entries(detail).find(([k, v]) => /temp/i.test(k) && typeof v === 'number')],
    [op === 'SRP' ? 'SRP Pump' : 'Steam Injection', null],
    ['Surface Production', detail && Object.entries(detail).find(([k, v]) => /prod|bopd/i.test(k) && typeof v === 'number')],
  ]
  const opText = Object.entries(params).map(([k, v]) => `${pretty(k)} ${v}`).join(' · ')
  return (
    <div className="flow">
      {stages.map(([name, kv], i) => (
        <div key={name} className="stage">
          <div className="node"><b>{name}</b><small>{kv ? `${pretty(kv[0])}: ${fmt(kv[1])}` : i === 2 ? opText : '—'}</small></div>
          {i < 3 && <div className="pipe"><i /></div>}
        </div>
      ))}
    </div>
  )
}

function curvesOf(p) {
  const arrs = Object.entries(p).filter(([, v]) => Array.isArray(v) && v.length > 1)
  const xKey = arrs.find(([k, v]) => /time|hour|day|^t_|_t$/i.test(k) && v.every((n) => typeof n === 'number'))?.[0]
  return arrs.filter(([k]) => k !== xKey).map(([k, v]) => ({
    key: k,
    data: v.map((d, i) => {
      if (typeof d === 'number') return { x: xKey ? p[xKey][i] : i, y: d }
      const nums = Object.entries(d).filter(([, n]) => typeof n === 'number')
      const xe = nums.find(([n]) => /time|hour|day|^t$|^x$/i.test(n)), ye = nums.find(([n]) => n !== xe?.[0] && /value|^y$|prod|temp|visc|rate/i.test(n)) || nums.find(([n]) => n !== xe?.[0])
      return { x: xe ? xe[1] : i, y: ye ? ye[1] : null }
    }),
  }))
}

function Chart({ title, data }) {
  return (
    <div className="chart">
      <h4>{pretty(title)}</h4>
      <ResponsiveContainer width="100%" height={200}>
        <LineChart data={data} margin={{ top: 8, right: 12, left: -8, bottom: 0 }}>
          <CartesianGrid stroke="#2a2f36" strokeDasharray="2 4" />
          <XAxis dataKey="x" stroke="#7b838d" fontSize={11} />
          <YAxis stroke="#7b838d" fontSize={11} />
          <Tooltip contentStyle={{ background: '#14181d', border: '1px solid #2f353d', fontSize: 12 }} />
          <Line type="monotone" dataKey="y" stroke="#3cc4d9" strokeWidth={2} dot={false} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}

function Results({ res }) {
  const p = res?.prediction?.predicted
  if (!p) return <p className="empty">No prediction returned by the model.</p>
  const scalars = Object.entries(p).filter(([, v]) => isScalar(v))
  return (
    <>
      <div className="metrics">{scalars.map(([k, v]) => <Metric key={k} k={k} v={v} />)}</div>
      <div className="charts">{curvesOf(p).map((c) => <Chart key={c.key} title={c.key} data={c.data} />)}</div>
    </>
  )
}

function Optimization({ opt, params }) {
  const o = opt.optimization?.optimal_params || {}
  const imp = opt.optimization?.improvement_vs_current
  const pred = opt.optimization?.predicted_result
  return (
    <div className="optgrid">
      <div>
        <h4>Current → Optimized</h4>
        <table><tbody>
          {Object.entries(o).map(([k, v]) => (
            <tr key={k}><td>{pretty(k)}</td><td className="cur">{params[k] ?? '—'}</td><td className="arrow">→</td><td className="new">{fmt(v)}</td></tr>
          ))}
        </tbody></table>
        {pred && typeof pred === 'object' && <div className="metrics sm">{Object.entries(pred.predicted || pred).filter(([, v]) => isScalar(v)).map(([k, v]) => <Metric key={k} k={k} v={v} />)}</div>}
      </div>
      <div>
        <h4>Expected improvement</h4>
        {imp && typeof imp === 'object'
          ? <div className="metrics sm">{Object.entries(imp).filter(([, v]) => isScalar(v)).map(([k, v]) => <Metric key={k} k={k} v={v} />)}</div>
          : <p className="empty">{imp != null ? String(imp) : 'No improvement data returned.'}</p>}
        <div className="reco"><span>Optimization recommendation · model output</span>
          <p>{typeof opt.recommendation === 'string' ? opt.recommendation : JSON.stringify(opt.recommendation)}</p></div>
      </div>
    </div>
  )
}

export default function App() {
  const [health, setHealth] = useState('checking')
  const [wells, setWells] = useState([])
  const [sel, setSel] = useState(null)
  const [detail, setDetail] = useState(null)
  const [op, setOp] = useState('SRP')
  const [params, setParams] = useState(defaults('SRP'))
  const [sim, setSim] = useState(null)
  const [opt, setOpt] = useState(null)
  const [busy, setBusy] = useState('')
  const [err, setErr] = useState('')

  const guard = async (label, fn) => {
    setBusy(label); setErr('')
    try { await fn() } catch (e) { setErr(e.message) } finally { setBusy('') }
  }

  const boot = () => guard('boot', async () => {
    try { await api.getHealth(); setHealth('online') } catch (e) { setHealth('offline'); throw e }
    const { wells: w } = await api.getWells()
    setWells(w); if (w[0]) setSel((s) => s || w[0].well_id)
  })
  useEffect(() => { boot() }, [])

  useEffect(() => {
    if (!sel) return
    setSim(null); setOpt(null); setDetail(null)
    guard('well', async () => setDetail(await api.getWell(sel)))
  }, [sel])

  const switchOp = (o) => { setOp(o); setParams(defaults(o)); setSim(null); setOpt(null) }
  const invalid = PARAMS[op].find((p) => !(params[p.k] >= p.min && params[p.k] <= p.max))
  const runSim = () => guard('sim', async () => setSim(await api.simulate(sel, op, params)))
  const runOpt = () => guard('opt', async () => setOpt(await api.optimize(sel, op, 'net_value')))

  const cur = wells.find((w) => w.well_id === sel)
  const detailScalars = detail ? Object.entries(detail).filter(([, v]) => isScalar(v)) : []
  const prodKey = (w) => Object.entries(w).find(([k, v]) => /prod|bopd/i.test(k) && typeof v === 'number')
  const totalProd = wells.length && wells.every(prodKey) ? wells.reduce((s, w) => s + prodKey(w)[1], 0) : null

  return (
    <div className="app">
      <header className="top">
        <div className="brand"><div className="logo">◭</div><div><h1>BAGHEWALA DIGITAL TWIN</h1><small>CSS &amp; SRP well optimization</small></div></div>
        <nav>{['Overview', 'Wells', 'Digital Twin', 'Simulation', 'Optimization'].map((n) => <a key={n} href={'#' + n.replace(' ', '')}>{n}</a>)}</nav>
        <div className="status">
          <span className={`led ${health}`} />{health === 'online' ? 'API connected' : health === 'offline' ? 'API offline' : 'Connecting'}
          <Badge t="warn">Prototype — Synthetic Data</Badge>
        </div>
      </header>

      {err && <div className="err" role="alert"><span>{err}</span>{health === 'offline' && <button onClick={boot}>Retry</button>}<button onClick={() => setErr('')}>Dismiss</button></div>}

      <section id="Overview" className="hero">
        <div><h2>Well Operations Command Center</h2><p>Digital twin intelligence for heavy-oil well monitoring, simulation and operational optimization.</p></div>
        <div className="kpis">
          <div className="kpi"><small>Active wells</small><b>{wells.length || '—'}</b></div>
          <div className="kpi"><small>Field production</small><b>{totalProd != null ? `${fmt(totalProd)} BOPD` : '—'}</b></div>
          <div className="kpi"><small>Digital twin</small><b className={health === 'online' ? 'okc' : ''}>{health === 'online' ? 'ONLINE' : 'OFFLINE'}</b></div>
        </div>
      </section>

      <main className="grid">
        <section id="Wells" className="panel span2">
          <h3>Field overview</h3>
          {busy === 'boot' && !wells.length ? <p className="empty">Loading wells from backend…</p>
            : wells.length ? <FieldMap wells={wells} sel={sel} onSelect={setSel} /> : <p className="empty">No wells loaded. Check that the backend is running at {api.BASE}.</p>}
          <div className="wellpick">
            {wells.map((w) => (
              <button key={w.well_id} className={w.well_id === sel ? 'on' : ''} onClick={() => setSel(w.well_id)}>
                <b>{w.well_id}</b><Badge t={tone(w.status)}>{w.status}</Badge>
              </button>
            ))}
          </div>
        </section>

        <section className="panel">
          <h3>Selected well {cur && <Badge t={tone(cur.status)}>{cur.status}</Badge>}</h3>
          <h2 className="wid">{sel || '—'}</h2>
          {busy === 'well' && <p className="empty">Loading well state…</p>}
          <div className="metrics sm">{detailScalars.map(([k, v]) => <Metric key={k} k={k} v={v} />)}</div>
        </section>

        <section id="DigitalTwin" className="panel span3">
          <h3>Digital twin state <Badge t="cyan">Live data flow</Badge></h3>
          <TwinFlow op={op} params={params} detail={detail} />
        </section>

        <section id="Simulation" className="panel span3">
          <div className="row">
            <h3>Operation mode</h3>
            <div className="toggle">{['CSS', 'SRP'].map((o) => <button key={o} className={op === o ? 'on' : ''} onClick={() => switchOp(o)}>{o}</button>)}</div>
          </div>
          <div className="params">
            {PARAMS[op].map((p) => (
              <label key={p.k}>
                <span>{p.label}<em>{p.unit}</em></span>
                <input type="range" min={p.min} max={p.max} step={p.step} value={params[p.k]} onChange={(e) => setParams({ ...params, [p.k]: +e.target.value })} />
                <input type="number" min={p.min} max={p.max} step={p.step} value={params[p.k]} onChange={(e) => setParams({ ...params, [p.k]: e.target.value === '' ? '' : +e.target.value })} />
              </label>
            ))}
          </div>
          {invalid && <p className="warnt">{invalid.label} must be between {invalid.min} and {invalid.max} {invalid.unit}.</p>}
          <button className="cta" disabled={!sel || !!busy || !!invalid} onClick={runSim}>{busy === 'sim' ? 'Simulation running… processing well state' : 'Run digital twin simulation'}</button>
        </section>

        <section className="panel span3">
          <h3>Digital twin prediction <Badge t="warn">Model output · prototype</Badge></h3>
          {busy === 'sim' ? <p className="empty pulse">Generating prediction…</p> : sim ? <Results res={sim} /> : <p className="empty">Run a simulation to see the model prediction for {sel || 'the selected well'}.</p>}
        </section>

        <section id="Optimization" className="panel span3 hl">
          <div className="row"><div><h3>AI optimization engine</h3><p className="sub">Find operating parameters subject to operational constraints.</p></div>
            <button className="cta amber" disabled={!sel || !!busy} onClick={runOpt}>{busy === 'opt' ? 'Optimizing…' : 'Run optimization'}</button></div>
          {opt ? <Optimization opt={opt} params={params} /> : <p className="empty">Run optimization to compare current and recommended parameters.</p>}
          {opt && <Badge t="warn">Model output · prototype</Badge>}
        </section>

        <section className="panel">
          <h3>AI engine</h3>
          <ul className="eng">
            <li>Digital twin<Badge t={health === 'online' ? 'ok' : 'bad'}>{health === 'online' ? 'Online' : 'Offline'}</Badge></li>
            <li>Prediction engine<Badge t={health === 'online' ? 'ok' : 'bad'}>{health === 'online' ? 'Ready' : 'Offline'}</Badge></li>
            <li>Optimization engine<Badge t={health === 'online' ? 'ok' : 'bad'}>{health === 'online' ? 'Ready' : 'Offline'}</Badge></li>
            <li>Data source<Badge t="warn">{cur?.data_source || 'synthetic'}</Badge></li>
          </ul>
        </section>

        <section className="panel span2">
          <h3>System architecture</h3>
          <div className="arch">{['Frontend', 'FastAPI backend', 'Digital twin / AI', 'Optimization engine', 'Recommendation'].map((s, i, a) => <span key={s}><b>{s}</b>{i < a.length - 1 && <i>→</i>}</span>)}</div>
        </section>
      </main>

      <footer><b>Prototype environment.</b> Data shown in this demonstration is synthetic and intended for prototype validation. It does not represent measured Baghewala field data.</footer>
    </div>
  )
}
