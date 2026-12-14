import { redirect } from "next/navigation";

// The Ask tool now lives on the story page.
export default function AskPage() {
  redirect("/#ask");
}
