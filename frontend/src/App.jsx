import { useState, useRef, useEffect } from 'react'

const API = '' // use Vite proxy: /chat, /catalog

function App() {
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [catalog, setCatalog] = useState(null)
  const scrollRef = useRef(null)

  useEffect(() => {
    fetch(API + '/catalog')
      .then((r) => r.json())
      .then((d) => setCatalog(d.videos || []))
      .catch(() => setCatalog([]))
  }, [])

  useEffect(() => {
    scrollRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const send = async () => {
    const text = input.trim()
    if (!text || loading) return
    setInput('')
    setMessages((m) => [...m, { role: 'user', body: text }])
    setLoading(true)
    try {
      const res = await fetch(API + '/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: text }),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Request failed')

      if (data.type === 'recommendation') {
        const v = (catalog || []).find((c) => c.id === data.recommended_video_id)
        setMessages((m) =>
          m.concat([
            {
              role: 'bot',
              type: 'recommendation',
              video: v || { id: data.recommended_video_id, title: data.recommended_video_id },
              reason: data.reason,
              confidence: data.confidence,
              nextVideoIds: data.next_video_ids || [],
              catalog,
            },
          ])
        )
      } else if (data.type === 'clarifying_question') {
        setMessages((m) =>
          m.concat([
            {
              role: 'bot',
              type: 'clarify',
              body: data.question,
            },
          ])
        )
      } else {
        setMessages((m) =>
          m.concat([{
            role: 'bot',
            type: 'error',
            body: data.message || 'Something went wrong.',
            ...(data.debug_raw_preview && { debugRawPreview: data.debug_raw_preview }),
          }])
        )
      }
    } catch (e) {
      setMessages((m) =>
        m.concat([
          {
            role: 'bot',
            type: 'error',
            body: e.message || 'Failed to get a response. Is the backend running?',
          },
        ])
      )
    } finally {
      setLoading(false)
    }
  }

  const restart = () => {
    setMessages([])
    setInput('')
  }

  return (
    <div className="chat-wrap">
      <header className="chat-header">
        <h1>Investing Advisor</h1>
        <button type="button" className="btn btn-restart" onClick={restart}>
          Restart
        </button>
      </header>

      <div className="chat-messages">
        {messages.length === 0 && (
          <div className="msg bot">
            <div className="role">Advisor</div>
            <div className="body">
              Hi! Tell me what you want to learn about stocks and investing (e.g. basics,
              ETFs, Roth IRA, dividends), your level (beginner/intermediate/advanced),
              and how much time you have. I’ll suggest the next video from our catalog.
            </div>
          </div>
        )}
        {messages.map((msg, i) => (
          <Message key={i} msg={msg} />
        ))}
        {loading && (
          <div className="msg bot loading">Thinking…</div>
        )}
        <div ref={scrollRef} />
      </div>

      <div className="chat-input-wrap">
        <input
          type="text"
          placeholder="e.g. stocks basics, ETFs, 20 min"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && send()}
          disabled={loading}
        />
        <button onClick={send} disabled={loading}>
          Send
        </button>
      </div>
    </div>
  )
}

function Message({ msg }) {
  if (msg.role === 'user') {
    return (
      <div className="msg user">
        <div className="role">You</div>
        <div className="body">{msg.body}</div>
      </div>
    )
  }

  if (msg.type === 'recommendation') {
    const v = msg.video
    const next = (msg.catalog || []).filter((c) => (msg.nextVideoIds || []).includes(c.id))

    return (
      <div className="msg bot">
        <div className="role">Advisor</div>
        <div className="video-card">
          <div className="title">{v?.title || v?.id}</div>
          <div className="meta">
            {v?.level} · {v?.duration_minutes} min
            {v?.outcomes?.length ? ` · ${v.outcomes.slice(0, 3).join(', ')}` : ''}
          </div>
          {v?.url && (
            <a href={v.url} target="_blank" rel="noopener noreferrer" className="link-watch">
              Watch video →
            </a>
          )}
        </div>
        <div className="reason">{msg.reason}</div>
        {next.length > 0 && (
          <div className="next-videos">
            Next: {next.map((n) => n.title).join(' → ')}
          </div>
        )}
      </div>
    )
  }

  return (
    <div className={`msg bot ${msg.type === 'error' ? 'error' : ''} ${msg.type === 'clarify' ? 'clarify' : ''}`}>
      <div className="role">Advisor</div>
      <div className="body">{msg.body}</div>
      {msg.debugRawPreview && (
        <details style={{ marginTop: '0.5rem' }}>
          <summary style={{ cursor: 'pointer', fontSize: '0.85rem', color: 'var(--muted)' }}>
            Debug: raw LLM response
          </summary>
          <pre className="debug-raw" style={{ marginTop: '0.25rem', fontSize: '0.75rem', whiteSpace: 'pre-wrap', wordBreak: 'break-word', color: 'var(--muted)', maxHeight: '12rem', overflow: 'auto' }}>
            {msg.debugRawPreview}
          </pre>
        </details>
      )}
    </div>
  )
}

export default App
