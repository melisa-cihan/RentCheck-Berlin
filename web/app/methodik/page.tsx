"use client";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { ErrorBox, Loading } from "@/components/ui";
import { api } from "@/lib/api";
import { useApi } from "@/lib/useApi";

export default function MethodsPage() {
  const text = useApi(api.methodology, []);
  if (text.error) return <ErrorBox error={text.error} />;
  if (!text.data) return <Loading />;
  return (
    <article className="prose-mc mx-auto max-w-3xl rounded-xl border border-border bg-surface p-6 sm:p-8">
      <ReactMarkdown remarkPlugins={[remarkGfm]}>{text.data}</ReactMarkdown>
    </article>
  );
}
