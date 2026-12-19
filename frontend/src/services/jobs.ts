export type AcceptedJob = {
  job_id: string
  status: string
  message: string
  generation_available: boolean
}

export type JobAttachment = {
  id: string
  filename: string
  file_type: string
  file_size: number
  created_at: string
}

export type JobDetails = {
  job_id: string
  status: string
  created_at: string
  updated_at: string
  attachments: JobAttachment[]
  generation_available: boolean
  error_message: string | null
  progress?: number | null
  stage?: string | null
  video_url?: string | null
  diagnostics?: string[]
}

type APIErrorPayload = { error?: { message?: string } }

async function sendRequest(url: string, init?: RequestInit): Promise<Response> {
  try {
    return await fetch(url, init)
  } catch {
    throw new Error('Could not connect to Vizelune’s local backend. Your inputs remain here; start FastAPI and try again.')
  }
}

async function readResponse<T>(response: Response): Promise<T> {
  let payload: T | APIErrorPayload
  try {
    payload = await response.json() as T | APIErrorPayload
  } catch {
    if (response.status >= 500 && !response.headers.get('content-type')?.includes('application/json')) {
      throw new Error('Could not connect to Vizelune’s local backend. Your inputs remain here; start FastAPI and try again.')
    }
    throw new Error('The local service returned an unreadable response.')
  }
  if (!response.ok) {
    const message = (payload as APIErrorPayload).error?.message
    throw new Error(message || `The local service returned HTTP ${response.status}.`)
  }
  return payload as T
}

export async function createGenerationJob(
  explanation: string,
  instructions: string,
  files: File[],
): Promise<AcceptedJob> {
  const formData = new FormData()
  formData.append('explanation', explanation)
  if (instructions.length > 0) formData.append('instructions', instructions)
  for (const file of files) formData.append('files', file, file.name)

  const response = await sendRequest('/api/v1/jobs', { method: 'POST', body: formData })
  return readResponse<AcceptedJob>(response)
}

export async function getGenerationJob(jobId: string): Promise<JobDetails> {
  const response = await sendRequest(`/api/v1/jobs/${encodeURIComponent(jobId)}`)
  return readResponse<JobDetails>(response)
}

export async function cancelGenerationJob(jobId: string): Promise<void> {
  const response = await sendRequest(`/api/v1/jobs/${encodeURIComponent(jobId)}/cancel`, { method: 'POST' })
  await readResponse(response)
}
