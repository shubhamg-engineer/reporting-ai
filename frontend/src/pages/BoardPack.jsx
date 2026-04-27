import React, { useState, useRef } from 'react';
import { Presentation, Download, RefreshCw, FileText, FileDown } from 'lucide-react';
import { usePersona } from '../context/PersonaContext';
import './BoardPack.css';

export default function BoardPack() {
  const { persona } = usePersona();
  const [pack, setPack] = useState(null);
  const [loading, setLoading] = useState(false);
  const packRef = useRef(null);

  const generatePack = async () => {
    setLoading(true);
    try {
      const res = await fetch('http://localhost:8000/api/v1/boardpack/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ persona: persona })
      });
      const data = await res.json();
      setPack(data);
    } catch (err) {
      console.error("Failed to generate board pack:", err);
    } finally {
      setLoading(false);
    }
  };

  const handleDownloadJSON = () => {
    if (!pack) return;
    const blob = new Blob([JSON.stringify(pack, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `board_pack_${pack.period.replace(' ', '_')}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleDownloadPDF = () => {
    if (!packRef.current) return;
    const printContents = packRef.current.innerHTML;
    const originalContents = document.body.innerHTML;
    const style = `<style>
      body { background: #0b0f19; color: #f8fafc; font-family: 'Inter', sans-serif; padding: 2rem; }
      .bp-meta, .bp-headline, .bp-section { background: rgba(20,25,40,0.9); border: 1px solid rgba(255,255,255,0.1); border-radius: 12px; padding: 1.5rem; margin-bottom: 1rem; }
      .meta-label { color: #94a3b8; font-size: 0.85rem; }
      .meta-val { color: #fff; font-weight: 600; }
      .sec-num { background: #3b82f6; color: #fff; border-radius: 50%; width: 28px; height: 28px; display: inline-flex; align-items: center; justify-content: center; font-size: 0.85rem; margin-right: 0.75rem; }
      h2, h3 { color: #f8fafc; }
    </style>`;
    document.body.innerHTML = style + printContents;
    window.print();
    document.body.innerHTML = originalContents;
    window.location.reload();
  };

  return (
    <div className="boardpack-container">
      <div className="bp-header">
        <div>
          <h1>Board Pack Generator</h1>
          <p>Automated 8-section strategy document generation.</p>
        </div>
        <div className="bp-actions">
          {pack && (
            <>
              <button className="secondary-btn" onClick={handleDownloadPDF}>
                <FileDown size={18} /> Export PDF
              </button>
              <button className="secondary-btn" onClick={handleDownloadJSON}>
                <Download size={18} /> Export JSON
              </button>
            </>
          )}
          <button className="primary-btn" onClick={generatePack} disabled={loading}>
            {loading ? <RefreshCw size={18} className="spin" /> : <Presentation size={18} />}
            {loading ? 'Generating...' : `Generate for ${persona}`}
          </button>
        </div>
      </div>

      {!pack && !loading && (
        <div className="bp-empty glass">
          <FileText size={48} className="text-muted" />
          <h2>No Board Pack Generated</h2>
          <p>Click the generate button to compile the latest financial context into an 8-section report.</p>
        </div>
      )}

      {loading && (
        <div className="bp-loading glass">
          <div className="loading-spinner"></div>
          <p>Assembling Board Pack using Groq Llama 3...</p>
          <span className="loading-steps">Analyzing KPIs &gt; Checking Anomalies &gt; Writing Narratives</span>
        </div>
      )}

      {pack && !loading && (
        <div className="bp-content" ref={packRef}>
          <div className="bp-meta glass">
            <div className="meta-item">
              <span className="meta-label">Period</span>
              <span className="meta-val">{pack.period}</span>
            </div>
            <div className="meta-item">
              <span className="meta-label">Generated For</span>
              <span className="meta-val">{pack.persona}</span>
            </div>
            <div className="meta-item">
              <span className="meta-label">AI Confidence</span>
              <span className={`meta-val ${pack.confidence > 0.8 ? 'text-success' : 'text-warning'}`}>
                {(pack.confidence * 100).toFixed(0)}%
              </span>
            </div>
            <div className="meta-item">
              <span className="meta-label">Generated At</span>
              <span className="meta-val">{new Date(pack.generated_at).toLocaleString()}</span>
            </div>
          </div>

          <div className="bp-headline glass">
            <h3>Executive Headline</h3>
            <p>"{pack.executive_headline}"</p>
          </div>

          <div className="bp-sections">
            {pack.sections.map((sec) => (
              <div key={sec.section_number} className="bp-section glass">
                <div className="sec-header">
                  <span className="sec-num">{sec.section_number}</span>
                  <h2>{sec.title}</h2>
                </div>
                <div className="sec-content">
                  {sec.content}
                </div>
                {sec.data_tables && (
                  <div className="sec-data">
                    <span className="data-note">Data tables included in export</span>
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
