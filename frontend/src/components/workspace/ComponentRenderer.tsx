"use client";

import { useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  Image as ImageIcon,
  Info,
  XCircle,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import { Skeleton } from "@/components/ui/skeleton";
import { Progress } from "@/components/ui/progress";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";

interface Props {
  type: string;
  props: Record<string, unknown>;
}

/**
 * Renders a single workspace component using Shadcn primitives.
 * Called from both the canvas and the standalone preview.
 */
export function ComponentRenderer({ type, props }: Props) {
  // Called unconditionally regardless of `type` — only the "switch"
  // case below actually uses it, but React's Rules of Hooks forbid
  // calling useState from inside a switch branch.
  const [switchOn, setSwitchOn] = useState(Boolean(props.checked));

  switch (type) {
    // ─── Typography ──────────────────────────────────────
    case "heading": {
      const level = Number(props.level || 1);
      const text = String(props.text || "Heading");
      const cls =
        level === 1
          ? "text-3xl font-bold tracking-tight"
          : level === 2
          ? "text-2xl font-semibold tracking-tight"
          : level === 3
          ? "text-xl font-semibold"
          : "text-lg font-medium";
      const Tag = ("h" + Math.min(Math.max(level, 1), 4)) as "h1";
      return <Tag className={cls}>{text}</Tag>;
    }

    case "text": {
      const size = String(props.size || "base");
      const cls =
        size === "sm" ? "text-sm text-slate-700"
        : size === "lg" ? "text-lg text-slate-700"
        : "text-base text-slate-700";
      return <p className={cls}>{String(props.text || "")}</p>;
    }

    case "label":
      return (
        <Label className="text-sm font-medium">
          {String(props.text || "Label")}
        </Label>
      );

    case "separator":
      return <Separator className="my-2" />;

    case "link":
      return (
        <a
          href={String(props.href || "#")}
          className="text-sm font-medium text-terracotta-600 hover:text-terracotta-700 underline underline-offset-2"
          onClick={(e) => e.preventDefault()}
        >
          {String(props.text || "Learn more")}
        </a>
      );

    // ─── Buttons ─────────────────────────────────────────
    case "button": {
      const variant = String(props.variant || "default") as
        | "default"
        | "secondary"
        | "outline"
        | "ghost"
        | "destructive"
        | "link";
      const size = String(props.size || "default") as
        | "sm"
        | "default"
        | "lg"
        | "icon";
      return (
        <Button variant={variant} size={size}>
          {String(props.text || "Button")}
        </Button>
      );
    }

    // ─── Inputs ──────────────────────────────────────────
    case "input":
      return (
        <Input
          placeholder={String(props.placeholder || "")}
          type={String(props.type || "text")}
        />
      );

    case "textarea":
      return (
        <Textarea
          placeholder={String(props.placeholder || "")}
          rows={Number(props.rows || 4)}
        />
      );

    case "select": {
      const options = String(props.options || "Option 1, Option 2")
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      return (
        <div className="w-full max-w-xs space-y-1.5">
          {!!props.label && (
            <Label className="text-sm font-medium">{String(props.label)}</Label>
          )}
          <Select>
            <SelectTrigger>
              <SelectValue placeholder={String(props.placeholder || "Select…")} />
            </SelectTrigger>
            <SelectContent>
              {options.map((o) => (
                <SelectItem key={o} value={o}>
                  {o}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      );
    }

    case "checkbox":
      return (
        <label className="inline-flex items-center gap-2 text-sm text-slate-700 cursor-pointer select-none">
          <input
            type="checkbox"
            defaultChecked={Boolean(props.checked)}
            className="w-4 h-4 rounded border-slate-300 text-terracotta-600 focus:ring-terracotta-500/40"
          />
          {String(props.label || "Checkbox")}
        </label>
      );

    case "switch": {
      const on = switchOn;
      return (
        <label className="inline-flex items-center gap-2.5 text-sm text-slate-700 cursor-pointer select-none">
          <button
            type="button"
            role="switch"
            aria-checked={on}
            onClick={() => setSwitchOn((v) => !v)}
            className={`relative inline-flex h-5 w-9 items-center rounded-full transition ${
              on ? "bg-terracotta-600" : "bg-slate-300"
            }`}
          >
            <span
              className={`inline-block h-4 w-4 transform rounded-full bg-white transition ${
                on ? "translate-x-4" : "translate-x-0.5"
              }`}
            />
          </button>
          {String(props.label || "Switch")}
        </label>
      );
    }

    case "radio-group": {
      const options = String(props.options || "Option 1, Option 2")
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      return (
        <fieldset className="space-y-2">
          {!!props.label && (
            <legend className="text-sm font-medium text-slate-700 mb-1">
              {String(props.label)}
            </legend>
          )}
          {options.map((o, i) => (
            <label
              key={o}
              className="flex items-center gap-2 text-sm text-slate-700 cursor-pointer select-none"
            >
              <input
                type="radio"
                name={`radio-preview-${props.label ?? "group"}`}
                defaultChecked={i === 0}
                className="w-4 h-4 border-slate-300 text-terracotta-600 focus:ring-terracotta-500/40"
              />
              {o}
            </label>
          ))}
        </fieldset>
      );
    }

    // ─── Display ─────────────────────────────────────────
    case "badge": {
      const variant = String(props.variant || "default") as
        | "default"
        | "secondary"
        | "outline"
        | "destructive";
      return <Badge variant={variant}>{String(props.text || "Badge")}</Badge>;
    }

    case "card":
      return (
        <Card className="max-w-md">
          <CardHeader>
            <CardTitle>{String(props.title || "Card title")}</CardTitle>
            {!!props.description && (
              <CardDescription>{String(props.description)}</CardDescription>
            )}
          </CardHeader>
          <CardContent>
            <p className="text-sm text-slate-600">{String(props.body || "")}</p>
          </CardContent>
        </Card>
      );

    case "progress":
      return (
        <div className="w-full max-w-md">
          <Progress value={Number(props.value || 0)} />
        </div>
      );

    case "skeleton":
      return (
        <Skeleton
          className="rounded"
          style={{
            width: Number(props.width || 240) + "px",
            height: Number(props.height || 16) + "px",
          }}
        />
      );

    case "alert": {
      const variant = String(props.variant || "info") as
        | "info" | "success" | "warning" | "error";
      const styles: Record<typeof variant, { cls: string; Icon: typeof Info }> = {
        info: { cls: "bg-sky-50 border-sky-200 text-sky-800", Icon: Info },
        success: { cls: "bg-emerald-50 border-emerald-200 text-emerald-800", Icon: CheckCircle2 },
        warning: { cls: "bg-amber-50 border-amber-200 text-amber-800", Icon: AlertTriangle },
        error: { cls: "bg-red-50 border-red-200 text-red-800", Icon: AlertCircle },
      };
      const { cls, Icon } = styles[variant] ?? styles.info;
      return (
        <div className={`w-full max-w-md rounded-lg border px-4 py-3 ${cls}`}>
          <div className="flex items-start gap-2.5">
            <Icon className="w-4 h-4 mt-0.5 shrink-0" />
            <div>
              {!!props.title && <div className="text-sm font-semibold">{String(props.title)}</div>}
              {!!props.body && <div className="text-sm mt-0.5 opacity-90">{String(props.body)}</div>}
            </div>
          </div>
        </div>
      );
    }

    case "avatar": {
      const name = String(props.name || "?");
      const size = String(props.size || "md") as "sm" | "md" | "lg";
      const sizeClass =
        size === "sm" ? "w-8 h-8 text-xs" : size === "lg" ? "w-16 h-16 text-lg" : "w-10 h-10 text-sm";
      const parts = name.trim().split(/\s+/).filter(Boolean);
      const initials = parts.length === 0
        ? "?"
        : parts.length === 1
        ? parts[0][0].toUpperCase()
        : (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
      return (
        <div
          className={`${sizeClass} rounded-full bg-terracotta-100 text-terracotta-700 flex items-center justify-center font-semibold shrink-0`}
        >
          {initials}
        </div>
      );
    }

    case "image-placeholder":
      return (
        <div
          className="flex flex-col items-center justify-center gap-1.5 rounded-lg border-2 border-dashed border-slate-300 bg-slate-50 text-slate-400"
          style={{
            width: Number(props.width || 320) + "px",
            height: Number(props.height || 180) + "px",
          }}
        >
          <ImageIcon className="w-6 h-6" />
          {!!props.label && <span className="text-xs">{String(props.label)}</span>}
        </div>
      );

    case "list": {
      const items = String(props.items || "First item, Second item")
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      const Tag = props.ordered ? "ol" : "ul";
      return (
        <Tag className={`text-sm text-slate-700 space-y-1 ${props.ordered ? "list-decimal" : "list-disc"} list-inside`}>
          {items.map((item, i) => (
            <li key={i}>{item}</li>
          ))}
        </Tag>
      );
    }

    case "table": {
      const columns = String(props.columns || "Column 1, Column 2")
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      const rows = String(props.rows || "")
        .split("|")
        .map((row) => row.split(",").map((cell) => cell.trim()))
        .filter((row) => row.some(Boolean));
      return (
        <div className="w-full max-w-lg overflow-x-auto rounded-lg border border-slate-200">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 border-b border-slate-200">
              <tr>
                {columns.map((c) => (
                  <th key={c} className="px-3 py-2 font-medium text-slate-600">
                    {c}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {rows.map((row, i) => (
                <tr key={i}>
                  {columns.map((_, ci) => (
                    <td key={ci} className="px-3 py-2 text-slate-700">
                      {row[ci] ?? ""}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
    }

    // ─── Containers ──────────────────────────────────────
    case "tabs": {
      const labels = String(props.tabs || "Tab 1, Tab 2")
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      if (labels.length === 0) labels.push("Tab 1");
      return (
        <Tabs defaultValue={labels[0]} className="w-full max-w-md">
          <TabsList>
            {labels.map((l) => (
              <TabsTrigger key={l} value={l}>
                {l}
              </TabsTrigger>
            ))}
          </TabsList>
          {labels.map((l) => (
            <TabsContent key={l} value={l}>
              <p className="text-sm text-slate-600">Content for {l}</p>
            </TabsContent>
          ))}
        </Tabs>
      );
    }

    case "dialog":
      return (
        <Dialog>
          <DialogTrigger asChild>
            <Button variant="outline">
              {String(props.trigger || "Open dialog")}
            </Button>
          </DialogTrigger>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>{String(props.title || "Dialog")}</DialogTitle>
              <DialogDescription>{String(props.body || "")}</DialogDescription>
            </DialogHeader>
          </DialogContent>
        </Dialog>
      );

    case "dropdown-menu": {
      const items = String(props.items || "Item 1, Item 2")
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      return (
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="outline">
              {String(props.trigger || "Options")}
              <ChevronDown className="w-3.5 h-3.5 ml-1.5" />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent>
            {items.map((item, i) => (
              <DropdownMenuItem key={i}>{item}</DropdownMenuItem>
            ))}
          </DropdownMenuContent>
        </DropdownMenu>
      );
    }

    case "tooltip":
      return (
        <TooltipProvider>
          <Tooltip>
            <TooltipTrigger asChild>
              <Button variant="outline">{String(props.trigger || "Hover me")}</Button>
            </TooltipTrigger>
            <TooltipContent>
              <p>{String(props.content || "")}</p>
            </TooltipContent>
          </Tooltip>
        </TooltipProvider>
      );

    default:
      return (
        <div className="rounded border border-dashed border-slate-300 px-3 py-2 text-xs text-slate-400">
          Unknown component: {type}
        </div>
      );
  }
}
