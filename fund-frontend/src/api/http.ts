interface ApiErrorBody {
  message?: string
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    headers: {
      Accept: 'application/json',
      ...init?.headers,
    },
    ...init,
  })

  if (!response.ok) {
    let message = `请求失败（${response.status}）`
    try {
      const body = (await response.json()) as ApiErrorBody
      message = body.message || message
    } catch {
      // Non-JSON failures keep the HTTP status message.
    }
    throw new Error(message)
  }

  return response.json() as Promise<T>
}
