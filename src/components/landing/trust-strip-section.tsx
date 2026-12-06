"use client";

import { motion, useReducedMotion } from "framer-motion";
import { staggerChildren, fadeInUp, defaultViewport } from "@/lib/animations";

// ── Stats that demonstrate production credibility ────────────────────────────
// Verifiable product facts only; no unmeasured performance or volume claims.

const STATS = [
	{
		value: "4",
		label: "Adverse-action reasons",
		sub: "max per decision, SHAP-derived",
	},
	{
		value: "ECOA · FCRA",
		label: "Reason-code mapping",
		sub: "Reg B / FCRA §615 aligned",
	},
	{
		value: "SR 11-7",
		label: "Exam-package export",
		sub: "model, data and control evidence",
	},
	{
		value: "SHA-256",
		label: "Audit export digest",
		sub: "tamper-evident decision chain",
	},
];

// ── Component ────────────────────────────────────────────────────────────────

export function TrustStripSection() {
	const prefersReduced = useReducedMotion();

	return (
		<section
			aria-label="Platform capabilities"
			className="border-b border-surface-border bg-surface-raised py-12"
		>
			<div className="mx-auto max-w-6xl px-4 sm:px-6">
				<p className="mb-6 font-mono text-[10px] uppercase tracking-widest text-zinc-600">
					Product capabilities
				</p>
				<motion.div
					className="grid grid-cols-2 gap-6 md:grid-cols-4"
					variants={staggerChildren}
					initial={prefersReduced ? "visible" : "hidden"}
					whileInView="visible"
					viewport={defaultViewport}
				>
					{STATS.map((stat) => (
						<motion.div
							key={stat.label}
							variants={fadeInUp}
							className="flex flex-col gap-1 border-l border-surface-border pl-4 first:border-l-0 first:pl-0 md:first:border-l md:first:pl-4"
						>
							<p className="font-heading text-2xl font-bold tabular-nums text-zinc-50 sm:text-3xl">
								{stat.value}
							</p>
							<p className="text-sm font-medium text-zinc-300">
								{stat.label}
							</p>
							<p className="font-mono text-[10px] text-zinc-600">
								{stat.sub}
							</p>
						</motion.div>
					))}
				</motion.div>
			</div>
		</section>
	);
}
