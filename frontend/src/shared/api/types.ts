export type JsonPrimitive = string | number | boolean | null
export type JsonValue = JsonPrimitive | JsonValue[] | { [key: string]: JsonValue }

export interface ApiSuccess<T> {
  data: T
}

export interface ApiPagination {
  page: number
  page_size: number
  total_items: number
  total_pages: number
}

export interface ApiListResponse<T> {
  data: T[]
  meta: {
    pagination: ApiPagination
  }
}

export interface ApiErrorPayload {
  code: string
  message: string
  details: JsonValue
}

export interface ApiErrorEnvelope {
  error: ApiErrorPayload
}
