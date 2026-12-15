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
    <article className="prose-mc mx-auto max-w-3xl pt-12">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          table: ({ node: _node, ...props }) => (
            <div className="mb-6 overflow-x-auto rounded-2xl bg-surface p-2">
              <table {...props} />
            </div>
          ),
        }}
      >
        {text.data}
      </ReactMarkdown>
    </article>
  );
}
