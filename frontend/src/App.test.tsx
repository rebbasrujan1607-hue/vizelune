import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from './App'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('approved workspace interface', () => {
  it('shows a failed job diagnostic on the first status response', async () => {
    const user = userEvent.setup()
    const id = '870ae61c-e10f-4b68-8c92-e70285fbc345'
    vi.stubGlobal('fetch', vi.fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({
        job_id: id, status: 'accepted', message: 'Generation request received successfully.', generation_available: true,
      }), { status: 201 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({
        job_id: id, status: 'failed', attachments: [], generation_available: true,
        error_message: 'The explanation has unresolved objectives.',
      }))))
    render(<App />)
    await user.type(screen.getByLabelText(/Your explanation/), 'Explain this topic.')
    await user.click(screen.getByRole('button', { name: 'Generate Explanation Video' }))
    expect(await screen.findByText(/Status: failed.*unresolved objectives/)).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Download MP4' })).not.toBeInTheDocument()
  })

  it('offers the actual MP4 only after a completed job is returned', async () => {
    const user = userEvent.setup()
    const id = '870ae61c-e10f-4b68-8c92-e70285fbc345'
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({
        job_id: id, status: 'accepted', message: 'Generation request received successfully.', generation_available: true,
      }), { status: 201 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({
        job_id: id, status: 'completed', created_at: '2026-12-14T00:00:00Z',
        updated_at: '2026-12-14T00:00:01Z', attachments: [], generation_available: true,
        error_message: null, stage: 'completed', progress: 100, video_url: `/api/v1/jobs/${id}/video`,
      })))
    vi.stubGlobal('fetch', fetchMock)
    render(<App />)
    expect(screen.queryByRole('link', { name: 'Download MP4' })).not.toBeInTheDocument()
    await user.type(screen.getByLabelText(/Your explanation/), 'An AND gate needs two ones.')
    await user.click(screen.getByRole('button', { name: 'Generate Explanation Video' }))
    expect(await screen.findByRole('link', { name: 'Download MP4' })).toHaveAttribute('href', `/api/v1/jobs/${id}/video`)
    expect(screen.getByText('completed · 100%')).toBeInTheDocument()
  })

  it('renders the locked hero and explains local generation', () => {
    render(<App />)

    expect(screen.getByRole('heading', { name: 'See. Understand. Beyond.' })).toBeInTheDocument()
    expect(screen.getByText('Transform complex information into meaningful visual understanding.')).toBeInTheDocument()
    expect(screen.getByText('Local video generation')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Generate Explanation Video' })).toBeDisabled()
  })

  it('counts words and Unicode code points and enables a valid UI-only request', async () => {
    const user = userEvent.setup()
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({
        job_id: '870ae61c-e10f-4b68-8c92-e70285fbc345',
        status: 'accepted',
        message: 'Generation request received successfully.',
        generation_available: false,
      }), { status: 201, headers: { 'Content-Type': 'application/json' } }))
      .mockResolvedValueOnce(new Response(JSON.stringify({
        job_id: '870ae61c-e10f-4b68-8c92-e70285fbc345',
        status: 'accepted',
        created_at: '2026-12-14T00:00:00Z',
        updated_at: '2026-12-14T00:00:00Z',
        attachments: [],
        generation_available: false,
        error_message: null,
      }), { status: 200, headers: { 'Content-Type': 'application/json' } }))
    vi.stubGlobal('fetch', fetchMock)
    render(<App />)

    const explanation = screen.getByLabelText(/Your explanation/)
    await user.type(explanation, 'Line one{enter}line two 👋')

    const counter = screen.getByText('5 words').parentElement
    expect(counter).toHaveTextContent('19 characters')
    expect(screen.getByRole('button', { name: 'Generate Explanation Video' })).toBeEnabled()

    await user.click(screen.getByRole('button', { name: 'Generate Explanation Video' }))
    expect(await screen.findByText(/Job ID: 870ae61c-e10f-4b68-8c92-e70285fbc345\. Status: accepted\./)).toBeInTheDocument()
    expect(fetchMock).toHaveBeenCalledTimes(2)
    expect(fetchMock.mock.calls[0][0]).toBe('/api/v1/jobs')
    expect(fetchMock.mock.calls[1][0]).toBe('/api/v1/jobs/870ae61c-e10f-4b68-8c92-e70285fbc345')
    const requestBody = fetchMock.mock.calls[0][1].body as FormData
    expect(requestBody.get('explanation')).toBe('Line one\nline two 👋')
  })

  it('accepts and removes an allowlisted attachment and rejects unsupported types', async () => {
    const user = userEvent.setup({ applyAccept: false })
    render(<App />)
    const picker = screen.getByLabelText('Browse supporting resources')

    await user.upload(picker, new File(['notes'], 'reference.md', { type: 'text/markdown' }))
    const attachmentList = screen.getByRole('list', { name: 'Selected attachments' })
    expect(within(attachmentList).getByText('reference.md')).toBeInTheDocument()
    await user.click(within(attachmentList).getByRole('button', { name: 'Remove reference.md' }))
    expect(screen.queryByRole('list', { name: 'Selected attachments' })).not.toBeInTheDocument()

    await user.upload(picker, [
      new File(['binary'], 'program.exe', { type: 'application/octet-stream' }),
      new File(['plain'], 'no-extension'),
      new File(['hidden'], '.txt'),
    ])
    expect(screen.getByRole('alert')).toHaveTextContent('this file type is not supported')
    expect(screen.queryByText('program.exe')).not.toBeInTheDocument()
    expect(screen.queryByText('no-extension')).not.toBeInTheDocument()
    expect(screen.queryByText('.txt')).not.toBeInTheDocument()
  })

  it('shows backend validation failures without clearing the explanation', async () => {
    const user = userEvent.setup()
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({
      error: { code: 'attachments_too_large', message: 'Combined attachments cannot exceed 500,000,000 bytes.' },
    }), { status: 413, headers: { 'Content-Type': 'application/json' } })))
    render(<App />)

    const explanation = screen.getByLabelText(/Your explanation/)
    await user.type(explanation, 'Keep this explanation after a rejected upload.')
    await user.click(screen.getByRole('button', { name: 'Generate Explanation Video' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Combined attachments cannot exceed 500,000,000 bytes.')
    expect(explanation).toHaveValue('Keep this explanation after a rejected upload.')
  })

  it('enforces explanation and instruction limits by Unicode code point without truncating', () => {
    render(<App />)
    const explanation = screen.getByLabelText(/Your explanation/) as HTMLTextAreaElement
    const instructions = screen.getByLabelText('Additional instructions') as HTMLTextAreaElement
    const button = screen.getByRole('button', { name: 'Generate Explanation Video' })
    const exactExplanation = `x${'🙂'.repeat(999_999)}`

    fireEvent.change(explanation, { target: { value: exactExplanation } })
    expect(screen.getByText('1,000,000 characters')).toBeInTheDocument()
    expect(explanation).toHaveValue(exactExplanation)
    expect(button).toBeEnabled()

    fireEvent.change(explanation, { target: { value: `${exactExplanation}水` } })
    expect(screen.getByRole('alert')).toHaveTextContent('1,000,000 character limit')
    expect(explanation).toHaveValue(`${exactExplanation}水`)
    expect(button).toBeDisabled()

    fireEvent.change(explanation, { target: { value: 'Mixed language\n二つの行 and code: x += 1' } })
    fireEvent.change(instructions, { target: { value: '🌙'.repeat(10_000) } })
    expect(button).toBeEnabled()
    fireEvent.change(instructions, { target: { value: `${'🌙'.repeat(10_000)}x` } })
    expect(screen.getByRole('alert')).toHaveTextContent('10,000 characters or fewer')
    expect(instructions).toHaveValue(`${'🌙'.repeat(10_000)}x`)
    expect(button).toBeDisabled()
  })

  it('accepts multiple dropped attachments and enforces count and combined-size limits', async () => {
    render(<App />)
    const dropzone = screen.getByText('Drag and drop files here').parentElement!
    const makeSizedFile = (name: string, size: number) => {
      const file = new File(['x'], name, { type: 'text/plain' })
      Object.defineProperty(file, 'size', { value: size })
      return file
    }

    const exactLimitFiles = Array.from({ length: 5 }, (_, index) => makeSizedFile(`part-${index}.txt`, 100_000_000))
    fireEvent.drop(dropzone, { dataTransfer: { files: exactLimitFiles } })
    expect(screen.getByRole('list', { name: 'Selected attachments' }).children).toHaveLength(5)
    expect(screen.getByRole('button', { name: 'Generate Explanation Video' })).toBeDisabled()

    fireEvent.drop(dropzone, { dataTransfer: { files: [makeSizedFile('over-total.txt', 1)] } })
    expect(screen.getByRole('alert')).toHaveTextContent('attachments cannot exceed 500 MB total')

    for (const file of exactLimitFiles) {
      fireEvent.click(screen.getByRole('button', { name: `Remove ${file.name}` }))
    }
    expect(screen.queryByRole('list', { name: 'Selected attachments' })).not.toBeInTheDocument()

    fireEvent.drop(dropzone, { dataTransfer: { files: [makeSizedFile('over-individual.txt', 100_000_001)] } })
    expect(screen.getByRole('alert')).toHaveTextContent('files must be 100 MB or smaller')

    const picker = screen.getByLabelText('Browse supporting resources')
    const twentyFiles = Array.from({ length: 20 }, (_, index) => new File(['x'], `file-${index}.txt`))
    fireEvent.change(picker, { target: { files: twentyFiles } })
    expect(screen.getByRole('list', { name: 'Selected attachments' }).children).toHaveLength(20)
    fireEvent.change(picker, { target: { files: [new File(['x'], 'twenty-first.txt')] } })
    expect(screen.getByRole('alert')).toHaveTextContent('up to 20 files')
  })

  it('prevents a second submission while the first request is pending', async () => {
    const user = userEvent.setup()
    let resolveCreate!: (response: Response) => void
    const fetchMock = vi.fn()
      .mockImplementationOnce(() => new Promise<Response>((resolve) => { resolveCreate = resolve }))
      .mockResolvedValueOnce(new Response(JSON.stringify({
        job_id: '870ae61c-e10f-4b68-8c92-e70285fbc345',
        status: 'accepted',
        created_at: '2026-12-14T00:00:00Z',
        updated_at: '2026-12-14T00:00:00Z',
        attachments: [],
        generation_available: false,
        error_message: null,
      }), { status: 200, headers: { 'Content-Type': 'application/json' } }))
    vi.stubGlobal('fetch', fetchMock)
    render(<App />)

    await user.type(screen.getByLabelText(/Your explanation/), 'A valid explanation.')
    const button = screen.getByRole('button', { name: 'Generate Explanation Video' })
    await user.click(button)
    expect(screen.getByRole('button', { name: 'Preparing request…' })).toBeDisabled()
    expect(fetchMock).toHaveBeenCalledTimes(1)

    resolveCreate(new Response(JSON.stringify({
      job_id: '870ae61c-e10f-4b68-8c92-e70285fbc345',
      status: 'accepted',
      message: 'Generation request received successfully.',
      generation_available: false,
    }), { status: 201, headers: { 'Content-Type': 'application/json' } }))
    expect(await screen.findByText(/Job ID: 870ae61c-e10f-4b68-8c92-e70285fbc345/)).toBeInTheDocument()
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })

  it('submits optional instructions and multiple selected files as multipart fields', async () => {
    const user = userEvent.setup()
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({
        job_id: 'fe3f590e-13d5-4f90-a12e-64c6db945a56',
        status: 'accepted',
        message: 'Generation request received successfully.',
        generation_available: false,
      }), { status: 201, headers: { 'Content-Type': 'application/json' } }))
      .mockResolvedValueOnce(new Response(JSON.stringify({
        job_id: 'fe3f590e-13d5-4f90-a12e-64c6db945a56',
        status: 'accepted',
        created_at: '2026-12-14T00:00:00Z',
        updated_at: '2026-12-14T00:00:00Z',
        attachments: [
          { id: '1', filename: 'one.txt', file_type: 'txt', file_size: 1, created_at: '2026-12-14T00:00:00Z' },
          { id: '2', filename: 'two.md', file_type: 'md', file_size: 1, created_at: '2026-12-14T00:00:00Z' },
        ],
        generation_available: false,
        error_message: null,
      }), { status: 200, headers: { 'Content-Type': 'application/json' } }))
    vi.stubGlobal('fetch', fetchMock)
    render(<App />)

    await user.type(screen.getByLabelText(/Your explanation/), 'Explain the files without processing them.')
    await user.type(screen.getByLabelText('Additional instructions'), 'Store only.')
    await user.upload(screen.getByLabelText('Browse supporting resources'), [
      new File(['one'], 'one.txt', { type: 'text/plain' }),
      new File(['two'], 'two.md', { type: 'text/markdown' }),
    ])
    await user.click(screen.getByRole('button', { name: 'Generate Explanation Video' }))

    expect(await screen.findByText(/Job ID: fe3f590e-13d5-4f90-a12e-64c6db945a56\. Status: accepted\./)).toBeInTheDocument()
    expect(screen.getByText('Saved job · accepted · 2 attachments')).toBeInTheDocument()
    const formData = fetchMock.mock.calls[0][1].body as FormData
    expect(formData.get('instructions')).toBe('Store only.')
    expect((formData.getAll('files') as File[]).map((file) => file.name)).toEqual(['one.txt', 'two.md'])
  })

  it('preserves all form data after a network failure', async () => {
    const user = userEvent.setup()
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('offline')))
    render(<App />)

    const explanation = screen.getByLabelText(/Your explanation/)
    const instructions = screen.getByLabelText('Additional instructions')
    await user.type(explanation, 'Keep this explanation.')
    await user.type(instructions, 'Keep these instructions.')
    await user.upload(screen.getByLabelText('Browse supporting resources'), new File(['hello'], 'keep.txt'))
    await user.click(screen.getByRole('button', { name: 'Generate Explanation Video' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Could not connect to Vizelune’s local backend')
    expect(explanation).toHaveValue('Keep this explanation.')
    expect(instructions).toHaveValue('Keep these instructions.')
    expect(screen.getByText('keep.txt')).toBeInTheDocument()
  })

  it('treats the Vite proxy offline response as a backend connection failure', async () => {
    const user = userEvent.setup()
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('proxy connection refused', {
      status: 500,
      headers: { 'Content-Type': 'text/plain' },
    })))
    render(<App />)

    const explanation = screen.getByLabelText(/Your explanation/)
    await user.type(explanation, 'Preserve this while FastAPI is stopped.')
    await user.click(screen.getByRole('button', { name: 'Generate Explanation Video' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Could not connect to Vizelune’s local backend')
    expect(explanation).toHaveValue('Preserve this while FastAPI is stopped.')
  })
})
