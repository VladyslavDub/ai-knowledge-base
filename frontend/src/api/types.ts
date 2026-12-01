// Shapes returned by the Django REST API (see README "API").

export interface User {
  id: number;
  email: string;
  first_name: string;
  last_name: string;
  date_joined: string;
}

export interface AuthResponse {
  token: string;
  user: User;
}

export interface Paginated<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export type Role = "owner" | "member";

export interface Workspace {
  id: number;
  name: string;
  description: string;
  owner: string;
  role: Role;
  member_count: number;
  created_at: string;
  updated_at: string;
}

export type DocumentStatus = "pending" | "processing" | "ready" | "failed";

export interface KbDocument {
  id: number;
  title: string;
  file_type: "pdf" | "txt";
  size_bytes: number;
  status: DocumentStatus;
  error: string;
  page_count: number | null;
  chunk_count: number;
  /** Pending or processing and not stale (a stale run can be started again). */
  is_busy: boolean;
  uploaded_by: string | null;
  created_at: string;
  processed_at: string | null;
}

export interface Citation {
  number: number;
  document_id: number | null;
  document_title: string;
  page_number: number | null;
  text: string;
  score: number;
  chunk_id: number | null;
}

export type Rating = "up" | "down";

export interface Feedback {
  rating: Rating;
  comment: string;
  updated_at: string;
}

export interface Message {
  id: number;
  role: "user" | "assistant";
  content: string;
  not_found: boolean;
  citations: Citation[];
  feedback: Feedback | null;
  created_at: string;
}

export interface Conversation {
  id: number;
  title: string;
  message_count: number;
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail extends Conversation {
  messages: Message[];
}

export interface AskResponse {
  question: Message;
  answer: Message;
}
