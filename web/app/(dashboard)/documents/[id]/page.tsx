import { Suspense } from "react";

import { Spinner } from "@/components/ui/feedback";
import { DocumentDetailView } from "@/features/documents/components/DocumentDetailView";

async function Detail({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <DocumentDetailView id={id} />;
}

export default function DocumentPage(props: PageProps<"/documents/[id]">) {
  return (
    <Suspense fallback={<Spinner />}>
      <Detail params={props.params} />
    </Suspense>
  );
}
