import { useEffect, useId, useRef, useState, type ChangeEvent, type DragEvent, type FormEvent, type ReactNode } from 'react'
import { cancelGenerationJob, createGenerationJob, getGenerationJob, type AcceptedJob, type JobDetails } from './services/jobs'
import inputLimits from '../../shared/input_limits.json'
import './App.css'

const LIMITS = {
  explanation: inputLimits.explanationCodePoints,
  instructions: inputLimits.instructionsCodePoints,
  file: inputLimits.individualFileBytes,
  filesTotal: inputLimits.totalAttachmentBytes,
  fileCount: inputLimits.maxAttachments,
} as const

const ACCEPTED_EXTENSIONS = new Set<string>(inputLimits.allowedExtensions)

function decimalMegabytes(bytes: number) {
  return (bytes / 1_000_000).toLocaleString('en-US', { maximumFractionDigits: 0 })
}

type Attachment = { id: string; file: File }

function Icon({ name, size = 20 }: { name: string; size?: number }) {
  const shared = {
    width: size,
    height: size,
    viewBox: '0 0 24 24',
    fill: 'none',
    stroke: 'currentColor',
    strokeWidth: 1.7,
    strokeLinecap: 'round' as const,
    strokeLinejoin: 'round' as const,
    'aria-hidden': true as const,
  }

  switch (name) {
    case 'layers':
      return <svg {...shared}><path d="m12 3 9 5-9 5-9-5 9-5Z" /><path d="m3 12 9 5 9-5M3 16l9 5 9-5" /></svg>
    case 'folder':
      return <svg {...shared}><path d="M3 6.5A2.5 2.5 0 0 1 5.5 4H10l2 2h6.5A2.5 2.5 0 0 1 21 8.5v9a2.5 2.5 0 0 1-2.5 2.5h-13A2.5 2.5 0 0 1 3 17.5v-11Z" /></svg>
    case 'help':
      return <svg {...shared}><circle cx="12" cy="12" r="9.5" /><path d="M9.7 9a2.4 2.4 0 1 1 4.3 1.5c-1 1.2-2 1.4-2 3" /><path d="M12 17.3h.01" /></svg>
    case 'bell':
      return <svg {...shared}><path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9ZM10 21h4" /></svg>
    case 'chevron':
      return <svg {...shared}><path d="m7 10 5 5 5-5" /></svg>
    case 'upload':
      return <svg {...shared} width={44} height={44} viewBox="0 0 44 44" strokeWidth={1.8}><path d="M14 32h-2a8 8 0 0 1-.6-16A11.5 11.5 0 0 1 33 18a7 7 0 0 1-1 14h-2" /><path d="M22 35V20m-6 6 6-6 6 6" /></svg>
    case 'play':
      return <svg {...shared}><path d="m8 5 12 7-12 7V5Z" /></svg>
    case 'info':
      return <svg {...shared}><circle cx="12" cy="12" r="9.5" /><path d="M12 11v5m0-8h.01" /></svg>
    case 'close':
      return <svg {...shared}><path d="m6 6 12 12M18 6 6 18" /></svg>
    default:
      return null
  }
}

function BackgroundWrapper({ children }: { children: ReactNode }) {
  return (
    <div className="app-shell">
      <svg className="background-art" viewBox="0 0 1448 1086" preserveAspectRatio="none" aria-hidden="true" focusable="false">
        <defs>
          <linearGradient id="mountain-back" x1="0" x2="0.25" y1="0" y2="1"><stop stopColor="#d6c6f8" stopOpacity=".78" /><stop offset="1" stopColor="#eee9fa" stopOpacity="0" /></linearGradient>
          <linearGradient id="mountain-front" x1="0" x2="0" y1="0" y2="1"><stop stopColor="#c9b1f3" stopOpacity=".72" /><stop offset="1" stopColor="#eee9fa" stopOpacity="0" /></linearGradient>
          <linearGradient id="wave-left" x1="0" x2="1" y1="0" y2="1"><stop stopColor="#e8e1f6" stopOpacity=".72" /><stop offset="1" stopColor="#eeeafb" stopOpacity=".14" /></linearGradient>
          <linearGradient id="wave-right" x1="1" x2="0" y1="0" y2="1"><stop stopColor="#ded4f2" stopOpacity=".72" /><stop offset="1" stopColor="#eeeafb" stopOpacity=".08" /></linearGradient>
        </defs>
        <path d="M0 199c100 3 148 91 261 115 61 13 116 9 177 47v168H0V199Z" fill="url(#wave-left)" />
        <path d="M0 365c117-95 213-76 328-33 39 15 75 41 110 73v270H0V365Z" fill="#e9e4f6" opacity=".52" />
        <path d="M0 484c91-83 187-112 285-89 61 14 113 52 153 91v268H0V484Z" fill="#f0edf8" opacity=".84" />
        <path d="M1448 394c-95 64-130 124-258 151-55 12-99 20-151 59v224h409V394Z" fill="url(#wave-right)" />
        <path d="M1448 480c-112 4-191 51-281 105-53 32-88 61-128 112v195h409V480Z" fill="#e9e2f5" opacity=".58" />
        <path d="M1448 559c-97-9-190 45-267 111-47 40-94 82-142 125v151h409V559Z" fill="#f0edf8" opacity=".82" />
        <path d="M610 157c47-6 72-50 106-58 34-8 56 2 91 29 20 16 40 25 61 29-41 2-65-14-89-28-30-18-48-16-75 1-33 20-54 32-94 27Z" fill="url(#mountain-back)" />
        <path d="M688 157c27-9 43-26 61-31 29-8 43 3 68 17 21 12 34 15 54 17-28 5-52-5-71-16-21-12-32-13-52-3-20 10-35 18-60 16Z" fill="url(#mountain-front)" />
      </svg>
      {children}
    </div>
  )
}

function Header() {
  return (
    <header className="topbar">
      <a className="brand" href="#workspace" aria-label="Vizelune workspace">
        <svg className="brand-mark" viewBox="0 0 32 32" aria-hidden="true"><path d="M23.5 3.8A14 14 0 1 0 28 22.7 12.2 12.2 0 0 1 23.5 3.8Z" fill="currentColor" /><path d="M6.5 24.3c4.8 2.6 10.6 1.8 14.5-2.1-4.8 1.8-10.4 1.3-14.5-2.5v4.6Z" fill="#a68ade" /></svg>
        <span>Vizelune</span>
      </a>
      <span className="nav-divider" aria-hidden="true" />
      <nav className="primary-nav" aria-label="Primary navigation">
        <a className="nav-item nav-item-active" href="#workspace" aria-current="page"><Icon name="layers" size={21} /><span>Workspace</span></a>
        <button className="nav-item nav-unavailable" type="button" aria-disabled="true" aria-label="My Videos. Unavailable in this phase." title="Unavailable in this phase"><Icon name="folder" size={21} /><span>My Videos</span></button>
      </nav>
      <div className="nav-spacer" />
      <div className="utility-nav" aria-label="Unavailable features">
        <button type="button" className="icon-button nav-unavailable" aria-disabled="true" aria-label="Help. Unavailable in this phase." title="Unavailable in this phase"><Icon name="help" size={24} /></button>
        <button type="button" className="icon-button nav-unavailable" aria-disabled="true" aria-label="Notifications. Unavailable in this phase." title="Unavailable in this phase"><Icon name="bell" size={23} /></button>
        <button type="button" className="profile-button nav-unavailable" aria-disabled="true" aria-label="Profile menu. Unavailable in this phase." title="Unavailable in this phase"><span className="avatar">V</span><Icon name="chevron" size={18} /></button>
      </div>
    </header>
  )
}

function HeroSection() {
  return (
    <section className="hero-copy" aria-labelledby="hero-title">
      <h1 id="hero-title">See. Understand. <span className="beyond">Beyond.</span></h1>
      <p>Transform complex information into meaningful visual understanding.</p>
    </section>
  )
}

function wordCount(text: string) {
  const words = /\S+/gu
  let count = 0
  while (words.exec(text) !== null) count += 1
  return count
}

function codePointCount(text: string) {
  let count = 0
  for (let index = 0; index < text.length; index += 1) {
    const current = text.charCodeAt(index)
    const next = text.charCodeAt(index + 1)
    if (current >= 0xd800 && current <= 0xdbff && next >= 0xdc00 && next <= 0xdfff) index += 1
    count += 1
  }
  return count
}

function extensionOf(filename: string) {
  const basename = filename.split(/[\\/]/u).pop() ?? ''
  const separator = basename.lastIndexOf('.')
  if (separator <= 0 || separator === basename.length - 1) return ''
  return basename.slice(separator + 1).toLowerCase()
}

function formatBytes(bytes: number) {
  if (bytes < 1_000_000) return `${Math.max(1, Math.round(bytes / 1_000))} KB`
  return `${(bytes / 1_000_000).toFixed(bytes % 1_000_000 === 0 ? 0 : 1)} MB`
}

function ResourceUploader({ attachments, onAdd, onRemove, errors, onErrors }: {
  attachments: Attachment[]
  onAdd: (files: FileList | File[]) => void
  onRemove: (id: string) => void
  errors: string[]
  onErrors: (errors: string[]) => void
}) {
  const inputId = useId()
  const inputRef = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)

  function receiveFiles(files: FileList | File[]) {
    onAdd(files)
    if (inputRef.current) inputRef.current.value = ''
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault()
    setDragging(false)
    receiveFiles(event.dataTransfer.files)
  }

  function handleChange(event: ChangeEvent<HTMLInputElement>) {
    if (event.target.files) receiveFiles(event.target.files)
  }

  return (
    <section className="resource-section" aria-labelledby="resources-title">
      <h2 id="resources-title">Supporting resources</h2>
      <p className="section-hint">PDFs, PPTs, images, notes and source code — optional</p>
      <div className={`dropzone${dragging ? ' dropzone-active' : ''}`} onDragEnter={(event) => { event.preventDefault(); setDragging(true) }} onDragOver={(event) => event.preventDefault()} onDragLeave={(event) => { if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setDragging(false) }} onDrop={handleDrop}>
        <Icon name="upload" size={44} />
        <p className="drop-instruction">Drag and drop files here</p>
        <div className="browse-row"><span>or</span><button className="browse-button" type="button" onClick={() => inputRef.current?.click()}><Icon name="folder" size={20} />Browse files</button></div>
        <input ref={inputRef} id={inputId} className="visually-hidden" type="file" multiple accept={[...ACCEPTED_EXTENSIONS].map((ext) => `.${ext}`).join(',')} onChange={handleChange} aria-label="Browse supporting resources" />
      </div>
      {attachments.length > 0 && <ul className="attachment-list" aria-label="Selected attachments">{attachments.map(({ id, file }) => <li className="attachment-item" key={id}><Icon name="folder" size={18} /><span className="attachment-name" title={file.name}>{file.name}</span><span className="attachment-size">{formatBytes(file.size)}</span><button type="button" className="remove-attachment" aria-label={`Remove ${file.name}`} onClick={() => onRemove(id)}><Icon name="close" size={17} /></button></li>)}</ul>}
      {errors.length > 0 && <div className="validation-message" role="alert"><ul>{errors.map((error) => <li key={error}>{error}</li>)}</ul><button type="button" className="dismiss-errors" aria-label="Dismiss upload errors" onClick={() => onErrors([])}><Icon name="close" size={16} /></button></div>}
    </section>
  )
}

function ExplanationForm() {
  const [explanation, setExplanation] = useState('')
  const [instructions, setInstructions] = useState('')
  const [attachments, setAttachments] = useState<Attachment[]>([])
  const [uploadErrors, setUploadErrors] = useState<string[]>([])
  const [submitMessage, setSubmitMessage] = useState('')
  const [submitError, setSubmitError] = useState(false)
  const [acceptedJob, setAcceptedJob] = useState<AcceptedJob | null>(null)
  const [jobDetails, setJobDetails] = useState<JobDetails | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const activeJobId = acceptedJob?.generation_available ? acceptedJob.job_id : null
  useEffect(() => {
    if (!activeJobId) return
    let stopped = false
    let timer: ReturnType<typeof setTimeout>
    async function refresh() {
      try {
        const details = await getGenerationJob(activeJobId!)
        if (stopped) return
        setJobDetails(details)
        setSubmitMessage(`Job ID: ${details.job_id}. Status: ${details.status}.${details.error_message ? ` ${details.error_message}` : ''}`)
        if (['completed', 'failed', 'cancelled'].includes(details.status)) return
      } catch (error) {
        if (stopped) return
        setSubmitMessage(error instanceof Error ? error.message : 'Could not refresh job status.')
      }
      timer = setTimeout(refresh, 2000)
    }
    timer = setTimeout(refresh, 2000)
    return () => { stopped = true; clearTimeout(timer) }
  }, [activeJobId])
  const explanationError = explanation.trim().length === 0 ? 'Please enter your explanation.' : codePointCount(explanation) > LIMITS.explanation ? `Your explanation exceeds the ${LIMITS.explanation.toLocaleString('en-US')} character limit.` : ''
  const instructionError = codePointCount(instructions) > LIMITS.instructions
  const valid = !explanationError && !instructionError && uploadErrors.length === 0
  const combinedBytes = attachments.reduce((sum, attachment) => sum + attachment.file.size, 0)

  function clearSubmissionFeedback() {
    setSubmitMessage('')
    setSubmitError(false)
    setAcceptedJob(null)
    setJobDetails(null)
  }

  function addFiles(incoming: FileList | File[]) {
    const next: Attachment[] = []
    const errors: string[] = []
    let total = combinedBytes
    let count = attachments.length
    for (const file of Array.from(incoming)) {
      const extension = extensionOf(file.name)
      if (!ACCEPTED_EXTENSIONS.has(extension)) { errors.push(`${file.name}: this file type is not supported.`); continue }
      if (file.size === 0) { errors.push(`${file.name}: empty files cannot be added.`); continue }
      if (file.size > LIMITS.file) { errors.push(`${file.name}: files must be ${decimalMegabytes(LIMITS.file)} MB or smaller.`); continue }
      if (count >= LIMITS.fileCount) { errors.push(`You can attach up to ${LIMITS.fileCount} files.`); break }
      if (total + file.size > LIMITS.filesTotal) { errors.push(`${file.name}: attachments cannot exceed ${decimalMegabytes(LIMITS.filesTotal)} MB total.`); continue }
      next.push({ id: `${file.name}-${file.size}-${crypto.randomUUID()}`, file })
      total += file.size
      count += 1
    }
    setAttachments((current) => [...current, ...next])
    setUploadErrors(errors)
    clearSubmissionFeedback()
  }

  function removeAttachment(id: string) {
    setAttachments((current) => current.filter((attachment) => attachment.id !== id))
    setUploadErrors([])
    clearSubmissionFeedback()
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!valid || isSubmitting) return
    setIsSubmitting(true)
    setSubmitMessage('')
    setSubmitError(false)
    setAcceptedJob(null)
    setJobDetails(null)
    try {
      const accepted = await createGenerationJob(explanation, instructions, attachments.map(({ file }) => file))
      setAcceptedJob(accepted)
      setSubmitMessage(`${accepted.message} Job ID: ${accepted.job_id}. Status: ${accepted.status}.${accepted.generation_available ? '' : ' Video generation is unavailable.'}`)
      try {
        const details = await getGenerationJob(accepted.job_id)
        setJobDetails(details)
        setSubmitMessage(`${accepted.message} Job ID: ${details.job_id}. Status: ${details.status}.${details.error_message ? ` ${details.error_message}` : ''}${accepted.generation_available ? '' : ' Video generation is unavailable.'}`)
      } catch (error) {
        const detail = error instanceof Error ? error.message : 'The saved job status could not be refreshed.'
        setSubmitMessage(`${accepted.message} Job ID: ${accepted.job_id}. Status: ${accepted.status}. ${detail}`)
      }
    } catch (error) {
      setSubmitError(true)
      setSubmitMessage(error instanceof Error ? error.message : 'The request could not be submitted. Your inputs are still available; please try again.')
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <form className="workspace-card" onSubmit={handleSubmit} noValidate>
      <div className="field-group explanation-group">
        <label className="field-label" htmlFor="explanation">Your explanation <span aria-hidden="true">*</span></label>
        <textarea id="explanation" className="text-area explanation-area" value={explanation} onChange={(event) => { setExplanation(event.target.value); clearSubmissionFeedback() }} placeholder="Paste an AI-generated explanation here (e.g., from ChatGPT, Claude, or another tool)..." aria-required="true" aria-invalid={Boolean(explanationError)} aria-describedby={`explanation-count${explanationError && explanation.length > 0 ? ' explanation-error' : ''}`} />
        <div className="counter-row" id="explanation-count"><span>{wordCount(explanation)} words</span><span className="counter-dot">·</span><span>{codePointCount(explanation).toLocaleString()} characters</span></div>
        {explanationError && explanation.length > 0 && <p className="field-error" id="explanation-error" role="alert">{explanationError}</p>}
      </div>

      <ResourceUploader attachments={attachments} onAdd={addFiles} onRemove={removeAttachment} errors={uploadErrors} onErrors={setUploadErrors} />

      <div className="field-group instruction-group">
        <label className="field-label" htmlFor="instructions">Additional instructions</label>
        <textarea id="instructions" className="text-area instructions-area" value={instructions} onChange={(event) => { setInstructions(event.target.value); clearSubmissionFeedback() }} placeholder="Add any specific requirements or focus areas for the explanation video (e.g., target audience, key points to emphasize, preferred style)..." aria-invalid={instructionError} aria-describedby={instructionError ? 'instruction-error' : undefined} />
        {instructionError && <p className="field-error" id="instruction-error" role="alert">Additional instructions must be {LIMITS.instructions.toLocaleString('en-US')} characters or fewer.</p>}
      </div>

      <div className="form-footer">
        <div className="generation-notice" role="status" aria-live="polite"><span className="notice-icon"><Icon name="info" size={24} /></span><span className="notice-copy"><strong>Local video generation</strong><span>Supported explanations use local narration and rendering. Unsupported requests report their limitations.</span></span></div>
        <button className="generate-button" type="submit" disabled={!valid || isSubmitting}><Icon name="play" size={21} /><span>{isSubmitting ? 'Preparing request…' : 'Generate Explanation Video'}</span></button>
      </div>
      {submitMessage && <div className={`submit-message${submitError ? ' submit-error' : ''}`} role={submitError ? 'alert' : 'status'}>
        <p>{submitMessage}</p>
        {acceptedJob && <p className="job-meta">Saved job · {jobDetails?.status ?? acceptedJob.status}{jobDetails?.attachments.length ? ` · ${jobDetails.attachments.length} attachment${jobDetails.attachments.length === 1 ? '' : 's'}` : ''}</p>}
        {jobDetails?.progress != null && <p className="job-meta">{jobDetails.stage} · {jobDetails.progress}%</p>}
        {jobDetails?.status === 'completed' && acceptedJob && <a href={`/api/v1/jobs/${encodeURIComponent(acceptedJob.job_id)}/video`}>Download MP4</a>}
        {activeJobId && jobDetails && ['accepted', 'queued', 'processing'].includes(jobDetails.status) && <button type="button" onClick={() => { void cancelGenerationJob(activeJobId).catch((error: Error) => setSubmitMessage(error.message)) }}>Cancel generation</button>}
        {jobDetails?.diagnostics?.map((note, i) => <p className="job-meta" key={i}>{note}</p>)}
      </div>}
    </form>
  )
}

function App() {
  return (
    <BackgroundWrapper>
      <Header />
      <main id="workspace" className="main-content">
        <HeroSection />
        <ExplanationForm />
      </main>
    </BackgroundWrapper>
  )
}

export default App
