"use client";
import { PageHeader } from "@/components/app-shell";
import { MeetingBrowser } from "@/components/meeting/browser";

export default function Meetings() {
  return (<><PageHeader title="Meetings" subtitle="Every recording you have processed." /><MeetingBrowser /></>);
}
