import React, { useState, useRef, useEffect } from 'react';
import { Send, Bot, User, Sparkles } from 'lucide-react';
import './NLQuery.css';

export default function NLQuery() {
  const [messages, setMessages] = useState([
    { role: 'assistant', content: 'Hello. I am Reporting AI. Ask me any question about Alphabet\'s financial performance, KPIs, or anomalies.', sources: [] }
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const handleSend = async () => {
    if (!input.trim() || loading) return;

    const userMsg = input.trim();
    setInput('');
    setMessages(prev => [...prev, { role: 'user', content: userMsg, sources: [] }]);
    setLoading(true);

    try {
      const res = await fetch('http://localhost:8000/api/v1/query/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: userMsg, persona: 'CEO' })
      });
      const data = await res.json();
      
      setMessages(prev => [...prev, { 
        role: 'assistant', 
        content: data.answer, 
        sources: data.sources_cited 
      }]);
    } catch (err) {
      console.error(err);
      setMessages(prev => [...prev, { 
        role: 'assistant', 
        content: "I'm having trouble connecting to the intelligence engine.", 
        sources: [] 
      }]);
    } finally {
      setLoading(false);
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className="nlq-container">
      <div className="nlq-header">
        <h1>Reporting Assistant</h1>
        <p>Natural language Q&A over live financial data.</p>
      </div>

      <div className="chat-window glass">
        <div className="chat-messages">
          {messages.map((msg, idx) => (
            <div key={idx} className={`message-wrapper ${msg.role}`}>
              <div className="message-avatar">
                {msg.role === 'assistant' ? <Bot size={20} /> : <User size={20} />}
              </div>
              <div className="message-content">
                <div className="message-text">{msg.content}</div>
                {msg.sources?.length > 0 && (
                  <div className="message-sources">
                    <strong>Sources:</strong> {msg.sources.join(', ')}
                  </div>
                )}
              </div>
            </div>
          ))}
          {loading && (
            <div className="message-wrapper assistant">
              <div className="message-avatar"><Bot size={20} /></div>
              <div className="message-content">
                <div className="message-text typing-indicator">
                  <span>.</span><span>.</span><span>.</span>
                </div>
              </div>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        <div className="chat-input-area">
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="e.g. Why did gross margin drop last month?"
            rows={1}
          />
          <button className="send-btn" onClick={handleSend} disabled={!input.trim() || loading}>
            <Send size={18} />
          </button>
        </div>
      </div>
      
      <div className="suggestions glass">
        <h3><Sparkles size={16} /> Suggested Queries</h3>
        <div className="suggestion-chips">
          <button onClick={() => setInput("What is our current runway?")}>What is our current runway?</button>
          <button onClick={() => setInput("Why did gross margin change?")}>Why did gross margin change?</button>
          <button onClick={() => setInput("Show me CAC and LTV trend")}>Show me CAC and LTV trend</button>
        </div>
      </div>
    </div>
  );
}
