import { useCallback, useEffect, useState } from 'react'
import { api, TAGS } from './api'

const TABS = ['Report', 'Diet plan', 'Reminders', 'Hospitals']

export default function App() {
  const [members, setMembers] = useState([])
  const [activeId, setActiveId] = useState(null)
  const [tab, setTab] = useState('Report')
  const [aiMode, setAiMode] = useState(false)
  const [error, setError] = useState('')

  const loadMembers = useCallback(async () => {
    try {
      const list = await api.members()
      setMembers(list)
      setActiveId((id) => id ?? list[0]?.id ?? null)
    } catch (e) { setError(e.message) }
  }, [])

  useEffect(() => {
    loadMembers()
    api.health().then((h) => setAiMode(h.ai_mode)).catch(() => setError('Backend is not running on port 8000.'))
  }, [loadMembers])

  const active = members.find((m) => m.id === activeId)

  return (
    <div className="app">
      <header className="topbar no-print">
        <div>
          <h1>Family Health Companion</h1>
          <p className="muted">Understand reports · eat right · never miss a check-up</p>
        </div>
        <span className={`badge ${aiMode ? 'ok' : 'warn'}`}>{aiMode ? 'AI mode' : 'Offline mode'}</span>
      </header>

      {error && <p className="error no-print" role="alert">{error}</p>}

      <div className="layout">
        <aside className="sidebar no-print">
          <h2>Family</h2>
          <ul className="members">
            {members.map((m) => (
              <li key={m.id}>
                <button className={m.id === activeId ? 'member active' : 'member'} onClick={() => setActiveId(m.id)}>
                  <strong>{m.name}</strong>
                  <span className="muted">{m.relation}{m.age ? ` · ${m.age}` : ''}</span>
                </button>
              </li>
            ))}
          </ul>
          <AddMember onAdded={(m) => { setMembers((l) => [...l, m]); setActiveId(m.id) }} />
        </aside>

        <main className="content">
          {!active ? (
            <p className="empty">Add a family member to start.</p>
          ) : (
            <>
              <MemberCard member={active} onSaved={loadMembers}
                onDeleted={() => { setActiveId(null); loadMembers() }} />
              <nav className="tabs no-print" aria-label="Sections">
                {TABS.map((t) => (
                  <button key={t} className={t === tab ? 'tab active' : 'tab'} onClick={() => setTab(t)}>{t}</button>
                ))}
              </nav>
              {tab === 'Report' && <ReportTab member={active} onDone={loadMembers} />}
              {tab === 'Diet plan' && <DietTab member={active} />}
              {tab === 'Reminders' && <RemindersTab member={active} />}
              {tab === 'Hospitals' && <HospitalsTab member={active} />}
            </>
          )}
        </main>
      </div>
      <footer className="footer no-print">
        Emergency: call <strong>108</strong>. This app explains reports and suggests general healthy food. It does not diagnose. Always follow your doctor.
      </footer>
    </div>
  )
}

function AddMember({ onAdded }) {
  const [name, setName] = useState('')
  const [relation, setRelation] = useState('')
  const [age, setAge] = useState('')
  const submit = async (e) => {
    e.preventDefault()
    if (!name.trim()) return
    const m = await api.addMember({ name: name.trim(), relation, age: age ? Number(age) : null, vegetarian: true, diet_tags: [] })
    onAdded(m); setName(''); setRelation(''); setAge('')
  }
  return (
    <form className="card add" onSubmit={submit}>
      <label>Name<input value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Asha" /></label>
      <label>Relation<input value={relation} onChange={(e) => setRelation(e.target.value)} placeholder="e.g. Mother" /></label>
      <label>Age<input type="number" min="0" max="120" value={age} onChange={(e) => setAge(e.target.value)} /></label>
      <button type="submit" className="primary">Add member</button>
    </form>
  )
}

function MemberCard({ member, onSaved, onDeleted }) {
  const save = (patch) => api.updateMember(member.id, { ...member, ...patch }).then(onSaved)
  const toggleTag = (t) => {
    const tags = member.diet_tags.includes(t) ? member.diet_tags.filter((x) => x !== t) : [...member.diet_tags, t]
    save({ diet_tags: tags })
  }
  return (
    <section className="card member-card no-print">
      <div className="row between">
        <h2>{member.name} <span className="muted">{member.relation}</span></h2>
        <button className="link danger" onClick={() => { if (confirm(`Remove ${member.name} and all their data?`)) api.deleteMember(member.id).then(onDeleted) }}>Remove</button>
      </div>
      <p className="muted small">Health conditions (added from reports, or tap to set):</p>
      <div className="chips">
        {Object.entries(TAGS).map(([k, label]) => (
          <button key={k} className={member.diet_tags.includes(k) ? 'chip on' : 'chip'} aria-pressed={member.diet_tags.includes(k)} onClick={() => toggleTag(k)}>{label}</button>
        ))}
      </div>
      <label className="check">
        <input type="checkbox" checked={member.vegetarian} onChange={(e) => save({ vegetarian: e.target.checked })} /> Vegetarian
      </label>
    </section>
  )
}

function ReportTab({ member, onDone }) {
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState(null)
  const [history, setHistory] = useState([])
  const [err, setErr] = useState('')

  useEffect(() => {
    setResult(null)
    api.reports(member.id).then((h) => {
      setHistory(h)
      if (h.length) setResult({ summary: h[0].summary, red_flags: [], reminders_created: 0 })
    }).catch(() => {})
  }, [member.id])

  const upload = async (file) => {
    if (!file) return
    setBusy(true); setErr('')
    try {
      const r = await api.uploadReport(member.id, file)
      setResult(r); onDone()
      setHistory(await api.reports(member.id))
    } catch (e) { setErr(e.message) } finally { setBusy(false) }
  }

  const s = result?.summary
  return (
    <section className="card">
      <h3>Upload a medical report</h3>
      <p className="muted small">Discharge summary, lab report or prescription: PDF or photo (max 15 MB).</p>
      <label className="upload">
        <input type="file" accept="application/pdf,image/jpeg,image/png,image/webp" disabled={busy} onChange={(e) => upload(e.target.files[0])} />
        {busy ? 'Reading the report…' : 'Choose file'}
      </label>
      {err && <p className="error" role="alert">{err}</p>}

      {s && (
        <div className="summary">
          <h3>What the report says</h3>
          <p>{s.summary_plain}</p>
          {s.conditions.length > 0 && (<><h4>Conditions</h4><ul>{s.conditions.map((c, i) => (
            <li key={i}><strong>{c.name}</strong>{c.status && <span className="muted"> · {c.status}</span>}{c.plain_explanation && <div>{c.plain_explanation}</div>}</li>))}</ul></>)}
          {s.procedures.length > 0 && (<><h4>Surgeries / procedures</h4><ul>{s.procedures.map((p, i) => <li key={i}>{p}</li>)}</ul></>)}
          {s.medicines.length > 0 && (<><h4>Medicines</h4><ul>{s.medicines.map((m, i) => <li key={i}>{[m.name, m.dose, m.frequency, m.duration].filter(Boolean).join(' · ')}</li>)}</ul></>)}
          {s.follow_ups.length > 0 && (<><h4>Follow-ups</h4><ul>{s.follow_ups.map((f, i) => <li key={i}>{f.what}{f.date && <strong> · {f.date}</strong>}</li>)}</ul></>)}
          {s.questions_for_doctor.length > 0 && (<><h4>Ask the doctor</h4><ul>{s.questions_for_doctor.map((q, i) => <li key={i}>{q}</li>)}</ul></>)}
          <RedFlags flags={[...s.warning_signs, ...result.red_flags]} />
          {result.reminders_created > 0 && <p className="ok-text">{result.reminders_created} reminders added from this report.</p>}
        </div>
      )}

      {history.length > 0 && (
        <>
          <h4>Earlier reports</h4>
          <ul className="history">{history.map((h) => (
            <li key={h.id}><button className="link" onClick={() => setResult({ summary: h.summary, red_flags: [], reminders_created: 0 })}>{h.filename}</button> <span className="muted small">{h.created_at}</span></li>
          ))}</ul>
        </>
      )}
    </section>
  )
}

function RedFlags({ flags }) {
  if (!flags.length) return null
  return (
    <div className="redflags" role="note">
      <h4>Go to hospital / call 108 if:</h4>
      <ul>{[...new Set(flags)].map((f, i) => <li key={i}>{f}</li>)}</ul>
    </div>
  )
}

function DietTab({ member }) {
  const [lang, setLang] = useState('semi_english')
  const [data, setData] = useState(null)
  useEffect(() => { api.diet(member.id, lang).then(setData).catch(() => setData(null)) }, [member.id, member.diet_tags, member.vegetarian, lang])
  if (!data) return <section className="card">Loading…</section>
  const p = data.plan
  return (
    <section className="card diet">
      <div className="row between no-print">
        <label>Language{' '}
          <select value={lang} onChange={(e) => setLang(e.target.value)}>
            <option value="semi_english">Semi-English (Marathi)</option>
            <option value="english">English</option>
          </select>
        </label>
        <button className="primary" onClick={() => window.print()}>Print / Save PDF</button>
      </div>
      {member.diet_tags.length === 0 && <p className="muted no-print">No conditions set yet, so this is a general healthy plan. Upload a report or tap conditions above.</p>}
      <h2 className="print-title">{p.member_name} – Roj cha Diet Plan</h2>
      <table className="diet-table">
        <thead><tr><th>Time</th><th>What to eat</th></tr></thead>
        <tbody>{p.rows.map((r, i) => (
          <tr key={i}><td><strong>{r.label}</strong><br />{r.time}</td><td>{r.items}</td></tr>
        ))}</tbody>
      </table>
      <div className="two-col">
        <div className="eat"><h3>{lang === 'english' ? 'Eat often' : 'Nehmi khaa'}</h3><ul>{p.eat_often.map((x, i) => <li key={i}>{x}</li>)}</ul></div>
        <div className="avoid"><h3>{lang === 'english' ? 'Avoid' : 'Taala'}</h3><ul>{p.avoid.map((x, i) => <li key={i}>{x}</li>)}</ul></div>
      </div>
    </section>
  )
}

function RemindersTab({ member }) {
  const [list, setList] = useState([])
  const [title, setTitle] = useState('')
  const [kind, setKind] = useState('checkup')
  const [due, setDue] = useState('')
  const load = useCallback(() => api.reminders(member.id).then(setList).catch(() => {}), [member.id])
  useEffect(() => { load() }, [load])

  const add = async (e) => {
    e.preventDefault()
    if (!title.trim()) return
    await api.addReminder({ member_id: member.id, title: title.trim(), kind, due_date: due || null, repeat: kind === 'medicine' ? 'daily' : 'none' })
    setTitle(''); setDue(''); load()
  }
  const today = new Date().toISOString().slice(0, 10)

  return (
    <section className="card">
      <h3>Reminders & checklist</h3>
      <form className="row wrap" onSubmit={add}>
        <label className="grow">What<input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="e.g. Eye check-up" /></label>
        <label>Type
          <select value={kind} onChange={(e) => setKind(e.target.value)}>
            <option value="checkup">Check-up</option><option value="test">Test</option>
            <option value="medicine">Medicine (daily)</option><option value="physio">Physio</option><option value="other">Other</option>
          </select>
        </label>
        <label>Date<input type="date" value={due} onChange={(e) => setDue(e.target.value)} /></label>
        <button className="primary" type="submit">Add</button>
      </form>
      {list.length === 0 ? <p className="muted">No reminders yet. Uploading a report adds its follow-ups automatically.</p> : (
        <ul className="reminders">
          {list.map((r) => {
            const overdue = !r.done && r.due_date && r.due_date < today
            return (
              <li key={r.id} className={r.done ? 'done' : ''}>
                <label className="check">
                  <input type="checkbox" checked={r.done} onChange={() => api.toggleReminder(r.id, !r.done).then(load)} />
                  <span>{r.title}</span>
                </label>
                <span className={`tag ${r.kind}`}>{r.kind}{r.repeat !== 'none' ? ` · ${r.repeat}` : ''}</span>
                {r.due_date && <span className={overdue ? 'overdue' : 'muted'}>{overdue ? 'Overdue · ' : ''}{r.due_date}</span>}
                <button className="link danger" aria-label={`Delete ${r.title}`} onClick={() => api.deleteReminder(r.id).then(load)}>Delete</button>
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}

const SPECIALTY_FOR = { heart: 'cardi', high_bp: 'cardi', bone_recovery: 'ortho', head_injury: 'neuro', diabetes: 'diabet' }

function HospitalsTab({ member }) {
  const [radius, setRadius] = useState(8)
  const [list, setList] = useState(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const suggested = member.diet_tags.map((t) => SPECIALTY_FOR[t]).filter(Boolean)[0] || ''
  const [specialty, setSpecialty] = useState('')

  const find = () => {
    setErr(''); setBusy(true)
    navigator.geolocation.getCurrentPosition(
      async ({ coords }) => {
        try { setList(await api.hospitals(coords.latitude, coords.longitude, radius, specialty)) }
        catch (e) { setErr(e.message) } finally { setBusy(false) }
      },
      () => { setErr('Location permission is needed to find nearby hospitals.'); setBusy(false) },
    )
  }

  return (
    <section className="card">
      <h3>Hospitals near you</h3>
      <div className="row wrap">
        <label>Within (km)<input type="number" min="1" max="30" value={radius} onChange={(e) => setRadius(Number(e.target.value))} /></label>
        <label>Specialty filter (optional)<input value={specialty} onChange={(e) => setSpecialty(e.target.value)} placeholder={suggested || 'e.g. ortho, cardi'} /></label>
        <button className="primary" onClick={find} disabled={busy}>{busy ? 'Searching…' : 'Use my location'}</button>
      </div>
      {suggested && <p className="muted small">For {member.name}'s conditions, look for: <strong>{suggested}</strong> (most hospital names don't list specialties, so leave the filter empty to see all).</p>}
      {err && <p className="error" role="alert">{err}</p>}
      {list && (list.length === 0 ? <p className="muted">No hospitals found. Try a bigger distance or remove the filter.</p> : (
        <ul className="hospitals">{list.map((h, i) => (
          <li key={i}>
            <div><strong>{h.name}</strong><div className="muted small">{h.address}</div></div>
            <span>{h.distance_km} km</span>
            {h.phone && <a href={`tel:${h.phone}`}>Call</a>}
            <a href={h.maps_url} target="_blank" rel="noreferrer">Map</a>
          </li>
        ))}</ul>
      ))}
      <p className="muted small">Hospital data © OpenStreetMap contributors.</p>
    </section>
  )
}
