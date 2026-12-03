import gc
import json
import re
import sys
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from html import escape
from pathlib import Path
from time import perf_counter, time_ns
from uuid import uuid4

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

load_dotenv()

from src.adaptive_escalation import (
    EscalationDecision,
    decide_adaptive_escalation,
)
from src.anomaly_report_card import build_anomaly_report_card_html
from src.anomaly_analogs import find_historical_anomaly_analogs
from src.agent_coordinator import (
    AgentTraceStep,
    AgentWorkflowRun,
    build_agent_audit_record,
    run_agent_workflow,
)
from src.agent_router import RouteDecision, route_question
from src.answer_verifier import VerificationResult
from src.audited_company_onboarding import (
    AnnualReportCandidate,
    CandidateReportResult,
    build_candidate_report_result,
    build_onboarding_package,
    pending_annual_reports,
    select_recent_annual_reports,
    serialise_financial_history_draft,
    serialise_onboarding_package,
)
from src.balance_sheet_extractor import find_balance_sheet_figures
from src.browser_research_state import (
    MAX_EVIDENCE_CHECKPOINTS,
    MAX_LOCAL_WATCHLIST,
    MAX_RECENT_RESEARCH,
    MAX_RESEARCH_THESES,
    THESIS_STATUSES,
    THESIS_TOPICS,
    normalise_browser_research_state,
)
from src.cash_game_progress import (
    CASH_GAME_PROGRESS_VERSION,
    browser_cash_game_snapshot_wins,
    build_cash_game_progress_snapshot,
    clear_cash_game_progress_state,
    normalise_cash_game_progress_snapshot,
    restore_cash_game_progress_snapshot,
)
from src.baijiu_operating_quality import (
    build_baijiu_operating_quality,
    load_baijiu_operating_quality,
)
from src.cash_flow_extractor import find_cash_flow_figures
from src.cash_case_game import (
    build_cash_defense_committee_public_task,
    build_cash_evidence_lab_public_task,
    build_cash_cross_check_task,
    build_cash_defense_question,
    build_cash_evidence_case,
    build_cash_timing_question,
    evaluate_cash_clock_bins,
    evaluate_cash_defense_committee,
    evaluate_cash_evidence_selection,
    evaluate_cash_evidence_chain,
    evaluate_cash_evidence_classification,
    evaluate_cash_evidence_reading,
    evaluate_cash_gap_hypothesis,
    evaluate_cash_investigation_orders,
    normalise_cash_clock_command,
    normalise_cash_defense_committee_command,
    normalise_cash_evidence_lab_command,
)
from src.cash_game_characters import (
    CASH_GAME_MENTORS,
    MENTOR_BY_KEEPSAKE,
    mentor_for_step,
    normalise_keepsake_ids,
)
from src.cash_dual_clock_component import render_cash_dual_clock_game
from src.cash_office_search_component import render_cash_office_search
from src.cash_evidence_lab_component import render_cash_evidence_lab
from src.cash_defense_committee_component import (
    render_cash_defense_committee,
)
from src.cash_mentor_council_component import render_cash_mentor_council
from src.china_stock import (
    CompanyIdentity,
    DataSourceError,
    MarketActivityEvidence,
    MarketActivityEvent,
    MarketMetrics,
    add_moving_averages,
    build_company_identity,
    calculate_market_activity,
    calculate_market_metrics,
    download_official_pdf,
    fetch_announcements,
    fetch_company_directory,
    fetch_market_history,
    is_allowed_disclosure_url,
    resolve_company,
    scan_market_activity_events,
    select_latest_annual_report,
)
from src.company_industry import (
    audit_company_industry_catalog,
    load_company_industry_catalog,
)
from src.comprehensive_research import (
    ComprehensiveResearchBrief,
    build_comprehensive_research_brief,
)
from src.comprehensive_research_report import (
    build_comprehensive_research_audit_payload,
    build_comprehensive_research_report_html,
)
from src.cross_company_comparison import build_cross_company_comparison
from src.device_experience import (
    DEVICE_LABELS,
    effective_device_mode,
    infer_device_from_user_agent,
    normalise_device_preference,
)
from src.evidence_delta import (
    EvidenceDeltaReview,
    build_evidence_delta_report_html,
    build_evidence_delta_review,
    build_evidence_window,
)
from src.financial_statement_extractor import find_income_statement_figures
from src.financial_snapshot_review import (
    FinancialSnapshotReviewError,
    build_exportable_review_workpaper,
    build_financial_snapshot_review,
    confirm_snapshot_metric,
    correct_snapshot_metric,
    reject_snapshot_metric,
    serialise_review_workpaper,
    validate_financial_snapshot_review,
)
from src.financial_ratios import (
    current_ratio,
    liabilities_to_assets_ratio,
    net_profit_margin,
    revenue_growth,
)
from src.financial_history import (
    FinancialHistoryCase,
    audit_financial_history_catalog,
    load_financial_history_catalog,
    load_verified_financial_history,
    select_financial_history_as_of,
    verified_financial_history_codes,
)
from src.financial_anomaly_explanation import (
    build_financial_anomaly_review,
    load_financial_anomaly_cases,
)
from src.financial_anomaly_report import (
    build_financial_anomaly_report_html,
)
from src.financial_trend_lab import build_financial_trend_review
from src.public_financial_history import (
    AMOUNT_FIELDS, compare_public_financial_histories, fetch_public_financial_history,
    render_public_financial_report, validate_public_financial_history,
)
from src.research_case_public_financial_bridge import build_public_financial_case_patch, build_public_reconciliation_case_patch
from src.public_financial_reconciliation import build_public_financial_reconciliation
from src.official_restatement_evidence import validated_stored_restatement_evidence
from src.manual_financial_snapshot import build_manual_financial_snapshot
from src.flagship_cases import load_moutai_flagship_events
from src.historical_lens import (
    EvidenceRecord,
    EventEvidenceChain,
    build_event_evidence_chain,
    calculate_historical_snapshot,
    calculate_later_outcomes,
    filter_evidence_as_of,
    slice_market_as_of,
)
from src.historical_deep_link import parse_historical_deep_link
from src.historical_game_mission import (
    HISTORICAL_GAME_MISSION,
    HISTORICAL_MISSION_ID,
    build_historical_mission_reasoning_question,
    evaluate_historical_mission_date,
    evaluate_historical_mission_reasoning,
    resolve_historical_mission_clock_boundary,
)
from src.honour_archive import (
    FIRST_CASE_HONOUR_PREFIX,
    FIRST_CASE_MISSION_ID,
    FIRST_CASE_TITLE,
    HonourRecord,
    build_honour_archive_html,
    build_honour_poster_payload,
    build_honour_record,
    normalise_honour_record,
)
from src.llm_analyst import (
    LLMAnalystRun,
    run_llm_analyst,
    serialise_llm_run,
)
from src.limit_up_board import (
    LimitUpBoardSnapshot,
    build_limit_up_board_snapshot,
    fetch_limit_up_pool,
)
from src.market_anomaly_agent import (
    MarketAnomalyReport,
    build_market_anomaly_report,
)
from src.market_radar import (
    ResearchQueueRow,
    build_market_radar_row,
    build_research_queue_row,
    parse_watchlist_codes,
    rank_research_queue,
)
from src.on_demand_financial_snapshot import (
    OnDemandFinancialSnapshot,
    build_on_demand_financial_snapshot,
)
from src.pdf_extractor import ExtractedPage, extract_pdf_pages
from src.pdf_resource_policy import (
    GENERAL_OFFICIAL_PDF_MAX_BYTES,
    MANUAL_PDF_MAX_BYTES,
    ONBOARDING_PDF_MAX_BYTES,
    PDF_MAX_PAGES,
    PDF_MAX_TEXT_CHARACTERS,
    SNAPSHOT_PDF_MAX_BYTES,
)
from src.qa_benchmark import (
    BenchmarkCaseResult,
    BenchmarkSummary,
    evaluate_benchmark,
    load_benchmark_cases,
    summarise_benchmark,
)
from src.report_retriever import (
    ReportChunk,
    chunk_report_pages,
)
from src.report_metric_tool import MetricToolResult
from src.research_queue_report import build_research_queue_report_html
from src.research_case import (
    MAX_STORE_BYTES as RESEARCH_CASE_MAX_STORE_BYTES,
    STORE_KEY as RESEARCH_CASE_STORE_KEY,
    ResearchCaseCapacityError,
    ResearchCaseConflictError,
    ResearchCaseValidationError,
    empty_research_case_store,
    reduce_research_case_store,
    validate_research_case_store,
)
from src.research_case_bridge import build_comprehensive_research_case_patch
from src.research_case_annual_report_qa_bridge import (
    build_annual_report_qa_case_patch,
)
from src.research_case_evidence_delta_bridge import (
    build_evidence_delta_research_case_patch,
)
from src.research_case_financial_review_bridge import (
    build_financial_review_research_case_patch,
)
from src.research_case_historical_bridge import (
    build_historical_lens_case_patch,
)
from src.research_case_workpaper import (
    ResearchCaseWorkpaperError,
    build_research_case_workpaper,
    render_research_case_workpaper_html,
    serialise_research_case_workpaper,
)
from src.research_thesis_ledger import (
    build_thesis_ledger_report_html,
    matching_evidence_items,
    thesis_status_counts,
)
from src.volume_turnover_research import (
    VolumeTurnoverSnapshot,
    build_volume_turnover_history,
    build_volume_turnover_snapshot,
    calculate_effective_turnover,
)


CHINESE_USER_GUIDE_PATH = (
    PROJECT_ROOT / "docs" / "中文使用说明.md"
)
DEFAULT_RESEARCH_LOOKBACK_DAYS = 420
RADAR_RESEARCH_CONTEXT_KEY = "radar_research_context"
COMPREHENSIVE_BRIEF_KEY = "comprehensive_research_brief"
COMPREHENSIVE_ELAPSED_KEY = "comprehensive_research_elapsed_seconds"
RESEARCH_CASE_STORE_SESSION_KEY = "_wfz_research_case_store"
RESEARCH_CASE_PENDING_SESSION_KEY = "_wfz_research_case_pending_store"
RESEARCH_CASE_PENDING_BASE_KEY = "_wfz_research_case_pending_base_revision"
RESEARCH_CASE_STORAGE_STATUS_KEY = "_wfz_research_case_storage_status"
RESEARCH_CASE_HYDRATED_KEY = "_wfz_research_case_hydrated"
FINANCIAL_SNAPSHOT_REVIEW_SESSION_KEY = "_wfz_financial_snapshot_review"
ANNUAL_REPORT_PARSED_SESSION_KEY = "_wfz_annual_report_parsed"


_BROWSER_RESEARCH_STORAGE = st.components.v2.component(
    name="wfz_browser_research_storage",
    html='<span class="wfz-browser-storage" aria-hidden="true"></span>',
    css=".wfz-browser-storage { display: none; }",
    js="""
    export default function({ data, setStateValue }) {
      const storageKey = data.storage_key;
      const maxRecent = Number(data.max_recent) || 6;
      const maxWatchlist = Number(data.max_watchlist) || 5;
      const maxEvidenceCheckpoints = Number(data.max_evidence_checkpoints) || 5;
      const maxResearchTheses = Number(data.max_research_theses) || 10;
      const thesisTopics = [
        "财务与业绩", "经营事项", "资本运作", "治理与风险", "其他"
      ];
      const thesisStatuses = [
        "待核验", "暂有证据支持", "出现反方证据", "已失效"
      ];

      const cleanText = (raw, limit, required = false) => {
        if (typeof raw !== "string") return required ? null : "";
        const cleaned = raw.trim().replace(/\\s+/g, " ").slice(0, limit);
        return required && !cleaned ? null : cleaned;
      };

      const isOfficialUrl = (raw) => {
        if (typeof raw !== "string") return false;
        try {
          const parsed = new URL(raw);
          const host = parsed.hostname.toLowerCase();
          const allowed = [
            "cninfo.com.cn", "sse.com.cn", "szse.cn", "bse.cn"
          ];
          return ["http:", "https:"].includes(parsed.protocol) && allowed.some(
            (item) => host === item || host.endsWith(`.${item}`)
          );
        } catch (_) {
          return false;
        }
      };

      const cleanCompany = (raw) => {
        if (!raw || typeof raw !== "object") return null;
        const fields = [
          "code", "name", "exchange", "exchange_name", "canonical_code"
        ];
        const company = {};
        for (const field of fields) {
          const value = typeof raw[field] === "string"
            ? raw[field].trim().slice(0, 80)
            : "";
          if (!value) return null;
          company[field] = value;
        }
        if (!/^\\d{6}$/.test(company.code)) return null;
        if (company.canonical_code !== `${company.code}.${company.exchange}`) {
          return null;
        }
        for (const field of ["last_researched_at", "added_at"]) {
          if (typeof raw[field] === "string" && raw[field].trim()) {
            company[field] = raw[field].trim().slice(0, 40);
          }
        }
        return company;
      };

      const cleanList = (raw, limit) => {
        if (!Array.isArray(raw)) return [];
        const seen = new Set();
        const result = [];
        for (const item of raw) {
          const company = cleanCompany(item);
          if (!company || seen.has(company.canonical_code)) continue;
          seen.add(company.canonical_code);
          result.push(company);
          if (result.length >= limit) break;
        }
        return result;
      };

      const cleanCheckpointList = (raw) => {
        if (!Array.isArray(raw)) return [];
        const seen = new Set();
        const result = [];
        for (const item of raw) {
          const company = cleanCompany(item);
          const checkedAt = typeof item?.evidence_checked_at === "string"
            ? item.evidence_checked_at.trim().slice(0, 40)
            : "";
          if (
            !company ||
            !checkedAt ||
            Number.isNaN(Date.parse(checkedAt)) ||
            seen.has(company.canonical_code)
          ) {
            continue;
          }
          seen.add(company.canonical_code);
          company.evidence_checked_at = checkedAt;
          result.push(company);
          if (result.length >= maxEvidenceCheckpoints) break;
        }
        return result;
      };

      const cleanThesis = (raw) => {
        const company = cleanCompany(raw);
        if (!company) return null;
        const thesisId = cleanText(raw?.thesis_id, 80, true);
        const hypothesis = cleanText(raw?.hypothesis, 240, true);
        const confirmation = cleanText(
          raw?.confirmation_criteria, 360, true
        );
        const invalidation = cleanText(
          raw?.invalidation_criteria, 360, true
        );
        const createdAt = cleanText(raw?.created_at, 40, true);
        const updatedAt = cleanText(raw?.updated_at, 40, true);
        if (
          !thesisId || !hypothesis || !confirmation || !invalidation ||
          !thesisTopics.includes(raw?.topic) ||
          !thesisStatuses.includes(raw?.status) ||
          !createdAt || Number.isNaN(Date.parse(createdAt)) ||
          !updatedAt || Number.isNaN(Date.parse(updatedAt))
        ) {
          return null;
        }
        Object.assign(company, {
          thesis_id: thesisId,
          hypothesis,
          confirmation_criteria: confirmation,
          invalidation_criteria: invalidation,
          topic: raw.topic,
          status: raw.status,
          created_at: createdAt,
          updated_at: updatedAt,
        });
        const reviewNote = cleanText(raw?.review_note, 360);
        if (reviewNote) company.review_note = reviewNote;
        const evidenceTitle = cleanText(raw?.evidence_title, 300);
        const evidenceUrl = cleanText(raw?.evidence_url, 500);
        const evidenceDate = cleanText(raw?.evidence_date, 10);
        if (
          evidenceTitle && evidenceUrl && evidenceDate &&
          isOfficialUrl(evidenceUrl) &&
          !Number.isNaN(Date.parse(evidenceDate))
        ) {
          Object.assign(company, {
            evidence_title: evidenceTitle,
            evidence_url: evidenceUrl,
            evidence_date: evidenceDate,
          });
        }
        return company;
      };

      const cleanThesisList = (raw) => {
        if (!Array.isArray(raw)) return [];
        const seen = new Set();
        const result = [];
        for (const item of raw) {
          const thesis = cleanThesis(item);
          if (!thesis || seen.has(thesis.thesis_id)) continue;
          seen.add(thesis.thesis_id);
          result.push(thesis);
          if (result.length >= maxResearchTheses) break;
        }
        return result;
      };

      const cleanSnapshot = (raw, status = "pending") => ({
        version: 3,
        recent: cleanList(raw?.recent, maxRecent),
        watchlist: cleanList(raw?.watchlist, maxWatchlist),
        evidence_checkpoints: cleanCheckpointList(raw?.evidence_checkpoints),
        research_theses: cleanThesisList(raw?.research_theses),
        last_command_id:
          typeof raw?.last_command_id === "string"
            ? raw.last_command_id.slice(0, 80)
            : null,
        storage_status: ["pending", "available", "unavailable"].includes(
          raw?.storage_status
        ) ? raw.storage_status : status,
      });

      let snapshot;
      let storageAvailable = true;
      try {
        const stored = JSON.parse(localStorage.getItem(storageKey) || "null");
        snapshot = cleanSnapshot(stored, "available");
        snapshot.storage_status = "available";
      } catch (_) {
        storageAvailable = false;
        snapshot = cleanSnapshot(data.known_snapshot, "unavailable");
        snapshot.storage_status = "unavailable";
      }

      const command = data.command;
      const company = cleanCompany(command?.company);
      if (
        company &&
        typeof command?.id === "string" &&
        command.id &&
        [
          "record_research",
          "toggle_watchlist",
          "save_evidence_checkpoint",
          "save_research_thesis",
          "update_research_thesis",
          "delete_research_thesis",
        ].includes(command.action) &&
        command.id !== snapshot.last_command_id
      ) {
        const code = company.canonical_code;
        const timestamp = String(command.timestamp || "").slice(0, 40);
        const timestampIsValid = Boolean(timestamp) && !Number.isNaN(
          Date.parse(timestamp)
        );
        let applied = false;
        if (command.action === "record_research") {
          company.last_researched_at = timestamp;
          snapshot.recent = [
            company,
            ...snapshot.recent.filter((item) => item.canonical_code !== code),
          ].slice(0, maxRecent);
          applied = true;
        } else if (command.action === "toggle_watchlist") {
          const exists = snapshot.watchlist.some(
            (item) => item.canonical_code === code
          );
          if (exists) {
            snapshot.watchlist = snapshot.watchlist.filter(
              (item) => item.canonical_code !== code
            );
          } else {
            company.added_at = String(command.timestamp || "").slice(0, 40);
            snapshot.watchlist = [company, ...snapshot.watchlist].slice(
              0,
              maxWatchlist
            );
          }
          applied = true;
        } else if (command.action === "save_evidence_checkpoint") {
          company.evidence_checked_at = timestamp;
          if (timestampIsValid) {
            snapshot.evidence_checkpoints = [
              company,
              ...snapshot.evidence_checkpoints.filter(
                (item) => item.canonical_code !== code
              ),
            ].slice(0, maxEvidenceCheckpoints);
            applied = true;
          }
        } else if (
          command.action === "save_research_thesis" && timestampIsValid
        ) {
          const thesis = cleanThesis({
            ...company,
            thesis_id: command.thesis_id,
            hypothesis: command.hypothesis,
            confirmation_criteria: command.confirmation_criteria,
            invalidation_criteria: command.invalidation_criteria,
            topic: command.topic,
            status: "待核验",
            created_at: timestamp,
            updated_at: timestamp,
          });
          if (thesis) {
            snapshot.research_theses = [
              thesis,
              ...snapshot.research_theses.filter(
                (item) => item.thesis_id !== thesis.thesis_id
              ),
            ].slice(0, maxResearchTheses);
            applied = true;
          }
        } else if (
          command.action === "update_research_thesis" && timestampIsValid
        ) {
          const thesisId = cleanText(command.thesis_id, 80, true);
          const index = snapshot.research_theses.findIndex(
            (item) => item.thesis_id === thesisId &&
              item.canonical_code === code
          );
          if (index >= 0 && thesisStatuses.includes(command.status)) {
            const thesis = cleanThesis({
              ...snapshot.research_theses[index],
              status: command.status,
              updated_at: timestamp,
              review_note: command.review_note,
              evidence_title: command.evidence_title,
              evidence_url: command.evidence_url,
              evidence_date: command.evidence_date,
            });
            if (thesis) {
              snapshot.research_theses[index] = thesis;
              applied = true;
            }
          }
        } else if (command.action === "delete_research_thesis") {
          const thesisId = cleanText(command.thesis_id, 80, true);
          if (thesisId) {
            snapshot.research_theses = snapshot.research_theses.filter(
              (item) => !(
                item.thesis_id === thesisId && item.canonical_code === code
              )
            );
            applied = true;
          }
        }
        if (applied) {
          snapshot.last_command_id = command.id.slice(0, 80);
          if (storageAvailable) {
            try {
              localStorage.setItem(storageKey, JSON.stringify(snapshot));
            } catch (_) {
              snapshot.storage_status = "unavailable";
            }
          }
        }
      }

      const known = cleanSnapshot(data.known_snapshot);
      if (JSON.stringify(snapshot) !== JSON.stringify(known)) {
        setStateValue("snapshot", snapshot);
      }
    }
    """,
)


_RESEARCH_CASE_STORAGE = st.components.v2.component(
    name="wfz_research_case_storage",
    html='<span class="wfz-research-case-storage" aria-hidden="true"></span>',
    css=".wfz-research-case-storage { display: none; }",
    js="""
    export default function({ data, setStateValue }) {
      const storageKey = data.storage_key;
      const maxBytes = Number(data.max_store_bytes) || 750000;
      const byteLength = (value) => new TextEncoder().encode(value).length;
      const publicSnapshot = (raw) => {
        if (!raw || typeof raw !== "object" || Array.isArray(raw)) return null;
        const result = { ...raw };
        delete result._wfz_writer_id;
        return result;
      };
      const cleanSnapshot = (raw) => {
        const publicValue = publicSnapshot(raw);
        if (
          !publicValue || publicValue.schema_version !== "1.0" ||
          !Number.isInteger(publicValue.store_revision) ||
          publicValue.store_revision < 0 ||
          !publicValue.cases || typeof publicValue.cases !== "object" ||
          Array.isArray(publicValue.cases)
        ) return null;
        try {
          const encoded = JSON.stringify(publicValue);
          if (byteLength(encoded) > maxBytes) return null;
          return JSON.parse(encoded);
        } catch (_) {
          return null;
        }
      };

      const writerId = typeof data.writer_id === "string"
        ? data.writer_id.slice(0, 80)
        : "";
      let snapshot = null;
      let storedWriterId = "";
      let storageStatus = "available";
      let writeCompleted = false;
      try {
        const encoded = localStorage.getItem(storageKey);
        if (encoded) {
          if (byteLength(encoded) > maxBytes) {
            storageStatus = "invalid";
          } else {
            const parsed = JSON.parse(encoded);
            storedWriterId = typeof parsed?._wfz_writer_id === "string"
              ? parsed._wfz_writer_id.slice(0, 80)
              : "";
            snapshot = cleanSnapshot(parsed);
            if (!snapshot) storageStatus = "invalid";
          }
        }
      } catch (_) {
        storageStatus = "unavailable";
      }

      if (data.write_enabled === true && storageStatus !== "invalid") {
        const known = cleanSnapshot(data.known_snapshot);
        const knownRevision = Number(known?.store_revision) || 0;
        const storedRevision = Number(snapshot?.store_revision) || 0;
        const baseRevision = Number(data.base_revision) || 0;
        const sameRevisionAndPayload = Boolean(
          known && snapshot && knownRevision === storedRevision &&
          JSON.stringify(known) === JSON.stringify(snapshot)
        );
        const ownsStoredRevision = Boolean(
          known && (
            !snapshot || storedRevision === baseRevision ||
            (writerId && storedWriterId === writerId)
          )
        );
        if (
          storageStatus === "available" && ownsStoredRevision &&
          (knownRevision > storedRevision || sameRevisionAndPayload || !snapshot)
        ) {
          try {
            const encoded = JSON.stringify({
              ...known,
              ...(writerId ? { _wfz_writer_id: writerId } : {}),
            });
            if (byteLength(encoded) > maxBytes) {
              storageStatus = "invalid";
            } else {
              localStorage.setItem(storageKey, encoded);
              snapshot = known;
              writeCompleted = true;
            }
          } catch (_) {
            storageStatus = "unavailable";
          }
        }
      }

      const knownSnapshot = cleanSnapshot(data.known_snapshot);
      // Python represents a never-saved store with its canonical empty value.
      // After the first status acknowledgement, null localStorage means that
      // same state. Re-emitting null on every render can overtake a page switch.
      const sameEmptyStore = snapshot === null && knownSnapshot &&
        knownSnapshot.store_revision === 0 &&
        knownSnapshot.active_case_id === null &&
        Object.keys(knownSnapshot.cases).length === 0 &&
        Array.isArray(knownSnapshot.applied_command_ids) &&
        knownSnapshot.applied_command_ids.length === 0;
      if (
        writeCompleted ||
        (!sameEmptyStore && JSON.stringify(snapshot) !== JSON.stringify(knownSnapshot)) ||
        storageStatus !== data.known_storage_status
      ) {
        setStateValue("snapshot", snapshot);
        setStateValue("storage_status", storageStatus);
      }
    }
    """,
)


_CASH_GAME_PROGRESS_STORAGE = st.components.v2.component(
    name="wfz_cash_game_progress_storage",
    html='<span class="wfz-game-progress-storage" aria-hidden="true"></span>',
    css=".wfz-game-progress-storage { display: none; }",
    js="""
    export default function({ data, setStateValue }) {
      const storageKey = data.storage_key;
      const cleanSnapshot = (raw) => {
        if (!raw || typeof raw !== "object" || Array.isArray(raw)) return null;
        if (raw.version !== 2 || typeof raw.game_player_name !== "string") {
          return null;
        }
        const encoded = JSON.stringify(raw);
        if (encoded.length > 30000) return null;
        try {
          return JSON.parse(encoded);
        } catch (_) {
          return null;
        }
      };
      const publicSnapshot = (raw) => {
        const cleaned = cleanSnapshot(raw);
        if (!cleaned) return null;
        const result = { ...cleaned };
        delete result._wfz_writer_id;
        return result;
      };

      const writerId = (
        typeof data.writer_id === "string" ? data.writer_id : ""
      );

      let snapshot = null;
      let storageStatus = "available";
      try {
        const encoded = localStorage.getItem(storageKey);
        if (encoded && encoded.length <= 30000) {
          try {
            snapshot = cleanSnapshot(JSON.parse(encoded));
          } catch (_) {
            snapshot = null;
          }
          if (!snapshot) localStorage.removeItem(storageKey);
        } else if (encoded) {
          localStorage.removeItem(storageKey);
        }
      } catch (_) {
        storageStatus = "unavailable";
      }

      if (data.write_enabled === true) {
        const known = cleanSnapshot(data.known_snapshot);
        const knownRevision = Number(known?.cash_game_progress_revision) || 0;
        const storedRevision = Number(snapshot?.cash_game_progress_revision) || 0;
        const baseRevision = Number(data.base_revision) || 0;
        const sameRevisionAndPayload = Boolean(
          known && snapshot && knownRevision === storedRevision &&
          JSON.stringify(known) === JSON.stringify(publicSnapshot(snapshot))
        );
        const ownsStoredRevision = Boolean(
          known && (
            !snapshot ||
            storedRevision === baseRevision ||
            (writerId && snapshot._wfz_writer_id === writerId)
          )
        );
        if (
          ownsStoredRevision &&
          (knownRevision > storedRevision || sameRevisionAndPayload || !snapshot)
        ) {
          snapshot = {
            ...known,
            ...(writerId ? { _wfz_writer_id: writerId } : {}),
          };
        }
        if (
          storageStatus === "available" &&
          ownsStoredRevision &&
          (knownRevision > storedRevision || sameRevisionAndPayload || !snapshot)
        ) {
          try {
            if (snapshot) {
              localStorage.setItem(storageKey, JSON.stringify(snapshot));
            } else {
              localStorage.removeItem(storageKey);
            }
          } catch (_) {
            storageStatus = "unavailable";
          }
        }
      }

      const knownSnapshot = publicSnapshot(data.known_snapshot);
      const returnedSnapshot = publicSnapshot(snapshot);
      if (
        JSON.stringify(returnedSnapshot) !== JSON.stringify(knownSnapshot) ||
        storageStatus !== data.known_storage_status
      ) {
        setStateValue("snapshot", returnedSnapshot);
        setStateValue("storage_status", storageStatus);
      }
    }
    """,
)


_DEVICE_EXPERIENCE_STORAGE = st.components.v2.component(
    name="wfz_device_experience_storage",
    html='<span class="wfz-device-storage" aria-hidden="true"></span>',
    css=".wfz-device-storage { display: none; }",
    js="""
    export default function({ data, setStateValue }) {
      const valid = new Set(["auto", "mobile", "desktop"]);
      const cleanPreference = (raw) => valid.has(raw) ? raw : "auto";
      let preference = "auto";
      let storageStatus = "available";
      try {
        preference = cleanPreference(localStorage.getItem(data.storage_key));
      } catch (_) {
        storageStatus = "unavailable";
      }

      const command = cleanPreference(data.preference_command);
      if (valid.has(data.preference_command)) {
        preference = command;
        if (storageStatus === "available") {
          try {
            localStorage.setItem(data.storage_key, preference);
          } catch (_) {
            storageStatus = "unavailable";
          }
        }
      }

      const viewportWidth = Math.min(
        Number(window.innerWidth) || 9999,
        Number(window.screen?.width) || 9999
      );
      const detected = viewportWidth <= 720
        ? "mobile"
        : "desktop";
      const effective = preference === "auto" ? detected : preference;
      const state = { preference, detected, effective, storage_status: storageStatus };
      if (JSON.stringify(state) !== JSON.stringify(data.known_state)) {
        setStateValue("state", state);
      }
    }
    """,
)


_HONOUR_ARCHIVE_STORAGE = st.components.v2.component(
    name="wfz_honour_archive_storage",
    html='<span class="wfz-honour-storage" aria-hidden="true"></span>',
    css=".wfz-honour-storage { display: none; }",
    js="""
    export default function({ data, setStateValue }) {
      const storageKey = data.storage_key;
      const missionId = data.mission_id;
      const caseTitle = data.case_title;
      const cleanName = (raw) => {
        if (typeof raw !== "string") return null;
        const value = raw.trim().replace(/\\s+/g, " ").slice(0, 12);
        return value || null;
      };
      const normaliseDate = (raw) => {
        const parsed = raw instanceof Date
          ? raw
          : new Date(String(raw || ""));
        if (Number.isNaN(parsed.getTime())) return null;
        return `${parsed.toISOString().slice(0, 19)}+00:00`;
      };
      const cleanStoredRecord = (raw) => {
        if (!raw || typeof raw !== "object") return null;
        const rank = Number(raw.completion_rank);
        const name = cleanName(raw.player_name);
        const completedAt = normaliseDate(raw.completed_at);
        const storedMissionId = String(raw.mission_id || "").slice(0, 80);
        const storedCaseTitle = String(raw.case_title || "").slice(0, 80);
        if (
          raw.version !== 1 || !storedMissionId || !storedCaseTitle || !name ||
          !Number.isInteger(rank) || rank < 1 || rank > 999999999 ||
          !completedAt
        ) return null;
        const honourNumber = String(rank).padStart(6, "0");
        if (raw.honour_number !== honourNumber) return null;
        return {
          version: 1,
          mission_id: storedMissionId,
          case_title: storedCaseTitle,
          player_name: name,
          completion_rank: rank,
          honour_number: honourNumber,
          completed_at: completedAt,
        };
      };

      let records = [];
      let storageStatus = "available";
      try {
        const stored = JSON.parse(localStorage.getItem(storageKey) || "[]");
        if (Array.isArray(stored)) {
          records = stored.map(cleanStoredRecord).filter(Boolean).slice(-50);
        }
      } catch (_) {
        storageStatus = "unavailable";
      }

      let record = records.find((item) => item.mission_id === missionId) || null;
      const playerName = cleanName(data.player_name);
      if (!record && data.completed === true && playerName) {
        const rank = records.reduce(
          (highest, item) => Math.max(highest, item.completion_rank), 0
        ) + 1;
        record = {
          version: 1,
          mission_id: missionId,
          case_title: caseTitle,
          player_name: playerName,
          completion_rank: rank,
          honour_number: String(rank).padStart(6, "0"),
          completed_at: normaliseDate(new Date()),
        };
        if (storageStatus === "available") {
          try {
            localStorage.setItem(
              storageKey,
              JSON.stringify([...records, record].slice(-50))
            );
          } catch (_) {
            storageStatus = "unavailable";
          }
        }
      }

      const renameTo = cleanName(data.rename_to);
      if (record && renameTo && record.player_name !== renameTo) {
        record = { ...record, player_name: renameTo };
        records = records.map((item) =>
          item.mission_id === missionId ? record : item
        );
        if (storageStatus === "available") {
          try {
            localStorage.setItem(storageKey, JSON.stringify(records.slice(-50)));
          } catch (_) {
            storageStatus = "unavailable";
          }
        }
      }

      const knownCandidate = cleanStoredRecord(data.known_record);
      const known = knownCandidate?.mission_id === missionId &&
        knownCandidate?.case_title === caseTitle ? knownCandidate : null;
      if (JSON.stringify(record) !== JSON.stringify(known)) {
        setStateValue("record", record);
      }
      if (storageStatus !== data.known_storage_status) {
        setStateValue("storage_status", storageStatus);
      }
    }
    """,
)


_HONOUR_POSTER = st.components.v2.component(
    name="wfz_honour_poster",
    html="""
    <section class="poster-shell">
      <div class="poster-preview" aria-label="抖音竖版荣誉档案预览"></div>
      <div class="poster-actions">
        <button type="button">下载抖音竖版荣誉海报（PNG）</button>
        <span class="poster-status" aria-live="polite"></span>
      </div>
    </section>
    """,
    css="""
    :host { color-scheme: light; }
    .poster-shell {
      display: grid;
      justify-items: center;
      gap: 18px;
      padding: 4px 0 10px;
      font-family: "PingFang SC", "Microsoft YaHei", sans-serif;
    }
    .poster-preview {
      box-sizing: border-box;
      position: relative;
      overflow: hidden;
      width: min(100%, 430px);
      aspect-ratio: 9 / 16;
      padding: 34px 30px;
      border: 1px solid rgba(33, 78, 127, 0.16);
      border-radius: 28px;
      background:
        radial-gradient(circle at 92% 12%, rgba(22, 156, 180, 0.22), transparent 30%),
        radial-gradient(circle at 2% 88%, rgba(100, 126, 210, 0.20), transparent 32%),
        linear-gradient(155deg, #f8fbff 0%, #e5f3fb 50%, #dfe8fb 100%);
      box-shadow: 0 24px 70px rgba(34, 70, 113, 0.16);
    }
    .poster-preview::before {
      content: "";
      position: absolute;
      width: 230px;
      height: 230px;
      top: -132px;
      right: -102px;
      border: 1px solid rgba(20, 78, 124, 0.17);
      border-radius: 50%;
      box-shadow: 0 0 0 34px rgba(255,255,255,.17), 0 0 0 68px rgba(255,255,255,.10);
    }
    .poster-brand, .poster-case, .poster-name-label, .poster-rank-label,
    .poster-number-label, .poster-date, .poster-disclaimer {
      text-transform: uppercase;
      letter-spacing: .11em;
    }
    .poster-brand { color: #226e84; font-size: 10px; font-weight: 800; }
    .poster-index {
      margin-top: 24px;
      color: rgba(31, 85, 134, 0.14);
      font-size: 92px;
      font-weight: 900;
      line-height: .82;
      letter-spacing: -.08em;
    }
    .poster-case { margin-top: 18px; color: #317184; font-size: 10px; font-weight: 800; }
    .poster-headline {
      max-width: 315px;
      margin: 8px 0 0;
      color: #102f52;
      font-size: clamp(25px, 6.8vw, 34px);
      font-weight: 850;
      line-height: 1.16;
      letter-spacing: -.045em;
    }
    .poster-identity {
      display: grid;
      grid-template-columns: 1fr auto;
      gap: 14px;
      align-items: end;
      margin-top: 24px;
      padding: 16px 0;
      border-top: 1px solid rgba(20, 68, 110, .16);
      border-bottom: 1px solid rgba(20, 68, 110, .16);
    }
    .poster-name-label, .poster-rank-label, .poster-number-label {
      color: #668096;
      font-size: 8px;
      font-weight: 800;
    }
    .poster-name { margin-top: 5px; color: #102f52; font-size: 25px; font-weight: 850; }
    .poster-rank { color: #128c99; font-size: 48px; font-weight: 900; line-height: .9; text-align: right; }
    .poster-story {
      margin: 22px 0 0;
      color: #2c4f6e;
      font-size: 12px;
      line-height: 1.85;
      white-space: pre-line;
    }
    .poster-skills { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 20px; }
    .poster-skill {
      padding: 6px 9px;
      border: 1px solid rgba(18, 140, 153, .19);
      border-radius: 999px;
      background: rgba(255,255,255,.55);
      color: #276278;
      font-size: 9px;
      font-weight: 700;
    }
    .poster-certificate {
      position: absolute;
      left: 30px;
      right: 30px;
      bottom: 52px;
      padding: 17px 18px;
      border: 1px solid rgba(255,255,255,.75);
      border-radius: 16px;
      background: rgba(255,255,255,.46);
      backdrop-filter: blur(12px);
    }
    .poster-number { margin-top: 5px; color: #102f52; font: 850 18px "Avenir Next", sans-serif; letter-spacing: .12em; }
    .poster-date { margin-top: 8px; color: #60778d; font-size: 8px; font-weight: 700; }
    .poster-disclaimer {
      position: absolute;
      left: 30px;
      right: 30px;
      bottom: 22px;
      color: #72879a;
      font-size: 6px;
      font-weight: 700;
      line-height: 1.4;
    }
    .poster-actions { display: grid; justify-items: center; gap: 8px; width: min(100%, 430px); }
    button {
      width: 100%;
      padding: 13px 18px;
      border: 0;
      border-radius: 13px;
      background: linear-gradient(110deg, #174f7b, #109aa1);
      color: white;
      font: 750 14px "PingFang SC", sans-serif;
      cursor: pointer;
      box-shadow: 0 12px 24px rgba(23, 79, 123, .18);
    }
    button:hover { filter: brightness(1.06); }
    button:focus-visible { outline: 3px solid rgba(16, 154, 161, .28); outline-offset: 3px; }
    .poster-status { min-height: 18px; color: #47677f; font-size: 11px; }
    @media (max-width: 420px) {
      .poster-preview { padding: 27px 24px; border-radius: 24px; }
      .poster-brand { font-size: 8px; }
      .poster-index { margin-top: 18px; font-size: 74px; }
      .poster-case { margin-top: 12px; font-size: 8px; }
      .poster-headline { margin-top: 6px; font-size: 25px; }
      .poster-identity { margin-top: 15px; padding: 11px 0; }
      .poster-name-label, .poster-rank-label, .poster-number-label { font-size: 7px; }
      .poster-name { font-size: 21px; }
      .poster-rank { font-size: 40px; }
      .poster-story { margin-top: 13px; font-size: 10px; line-height: 1.65; }
      .poster-skills { gap: 4px; margin-top: 11px; }
      .poster-skill { padding: 4px 6px; font-size: 7px; }
      .poster-certificate {
        left: 24px;
        right: 24px;
        bottom: 37px;
        padding: 11px 13px;
        border-radius: 13px;
      }
      .poster-number { margin-top: 3px; font-size: 15px; }
      .poster-date { margin-top: 5px; font-size: 6px; }
      .poster-disclaimer { left: 24px; right: 24px; bottom: 14px; font-size: 5px; }
    }
    """,
    js="""
    export default function({ data, parentElement }) {
      const root = parentElement.querySelector(".poster-preview");
      const button = parentElement.querySelector("button");
      const status = parentElement.querySelector(".poster-status");
      if (!root || !button || !status) return;
      root.replaceChildren();

      const add = (parent, tag, className, text = "") => {
        const node = document.createElement(tag);
        node.className = className;
        node.textContent = String(text);
        parent.appendChild(node);
        return node;
      };
      add(root, "div", "poster-brand", "FANGZHENG AI · RESEARCHER MISSION BUREAU");
      add(root, "div", "poster-index", "01");
      add(root, "div", "poster-case", `${data.case_title} · CASE ARCHIVED`);
      add(root, "h2", "poster-headline", data.headline);
      const identity = add(root, "div", "poster-identity");
      const nameBox = add(identity, "div", "poster-name-box");
      add(nameBox, "div", "poster-name-label", "ARCHIVED FOR / 调查员");
      add(nameBox, "div", "poster-name", data.player_name);
      const rankBox = add(identity, "div", "poster-rank-box");
      add(rankBox, "div", "poster-rank-label", "本设备通关位次");
      add(rankBox, "div", "poster-rank", data.rank_label);
      add(root, "p", "poster-story", data.story_lines.join("\\n"));
      const skills = add(root, "div", "poster-skills");
      data.capabilities.forEach((item) => add(skills, "span", "poster-skill", item));
      const certificate = add(root, "div", "poster-certificate");
      add(certificate, "div", "poster-number-label", "HONOUR ARCHIVE / 荣誉编号");
      add(certificate, "div", "poster-number", data.honour_number);
      add(certificate, "div", "poster-date", `${data.completed_on} · 王方正 · DURHAM UNIVERSITY`);
      add(root, "div", "poster-disclaimer", data.disclaimer);

      const drawText = (ctx, text, x, y, font, color) => {
        ctx.font = font;
        ctx.fillStyle = color;
        ctx.fillText(String(text), x, y);
      };
      const roundedRect = (ctx, x, y, width, height, radius) => {
        ctx.beginPath();
        ctx.roundRect(x, y, width, height, radius);
        ctx.fill();
      };
      const drawPoster = () => {
        const canvas = document.createElement("canvas");
        canvas.width = Number(data.width) || 1080;
        canvas.height = Number(data.height) || 1920;
        const ctx = canvas.getContext("2d");
        const gradient = ctx.createLinearGradient(0, 0, canvas.width, canvas.height);
        gradient.addColorStop(0, "#f8fbff");
        gradient.addColorStop(.52, "#e4f3fb");
        gradient.addColorStop(1, "#dce7fa");
        ctx.fillStyle = gradient;
        ctx.fillRect(0, 0, canvas.width, canvas.height);

        ctx.strokeStyle = "rgba(23,79,123,.12)";
        ctx.lineWidth = 3;
        [260, 360, 460].forEach((radius) => {
          ctx.beginPath();
          ctx.arc(1020, 20, radius, 0, Math.PI * 2);
          ctx.stroke();
        });
        ctx.fillStyle = "rgba(37,106,159,.08)";
        ctx.beginPath();
        ctx.arc(45, 1740, 360, 0, Math.PI * 2);
        ctx.fill();

        drawText(ctx, "FANGZHENG AI · RESEARCHER MISSION BUREAU", 86, 105,
          '800 26px "PingFang SC", sans-serif', "#226e84");
        drawText(ctx, "01", 80, 380, '900 250px "Avenir Next", sans-serif',
          "rgba(31,85,134,.12)");
        drawText(ctx, `${data.case_title} · CASE ARCHIVED`, 88, 465,
          '800 28px "PingFang SC", sans-serif', "#317184");
        drawText(ctx, "首案封存", 84, 570, '900 74px "PingFang SC", sans-serif', "#102f52");
        drawText(ctx, "拒绝用明天解释今天", 84, 660,
          '900 68px "PingFang SC", sans-serif', "#102f52");

        ctx.strokeStyle = "rgba(20,68,110,.18)";
        ctx.beginPath(); ctx.moveTo(86, 725); ctx.lineTo(994, 725); ctx.stroke();
        drawText(ctx, "ARCHIVED FOR / 调查员", 88, 782,
          '800 22px "PingFang SC", sans-serif', "#668096");
        drawText(ctx, data.player_name, 88, 855,
          '900 58px "PingFang SC", sans-serif', "#102f52");
        drawText(ctx, "本设备通关位次", 760, 782,
          '800 22px "PingFang SC", sans-serif', "#668096");
        ctx.textAlign = "right";
        drawText(ctx, data.rank_label, 990, 865,
          '900 110px "Avenir Next", sans-serif', "#128c99");
        ctx.textAlign = "left";
        ctx.beginPath(); ctx.moveTo(86, 910); ctx.lineTo(994, 910); ctx.stroke();

        let storyY = 995;
        data.story_lines.forEach((line) => {
          drawText(ctx, line, 88, storyY,
            '500 34px "PingFang SC", sans-serif', "#2c4f6e");
          storyY += 58;
        });
        let skillX = 88;
        data.capabilities.forEach((item) => {
          ctx.font = '750 27px "PingFang SC", sans-serif';
          const width = ctx.measureText(item).width + 54;
          ctx.fillStyle = "rgba(255,255,255,.62)";
          roundedRect(ctx, skillX, 1428, width, 64, 32);
          drawText(ctx, item, skillX + 27, 1470,
            '750 27px "PingFang SC", sans-serif', "#276278");
          skillX += width + 16;
        });

        ctx.fillStyle = "rgba(255,255,255,.58)";
        roundedRect(ctx, 82, 1545, 916, 230, 34);
        drawText(ctx, "HONOUR ARCHIVE / 荣誉编号", 126, 1615,
          '800 23px "PingFang SC", sans-serif', "#668096");
        drawText(ctx, data.honour_number, 126, 1700,
          '900 66px "Avenir Next", sans-serif', "#102f52");
        drawText(ctx, `${data.completed_on} · 王方正 · DURHAM UNIVERSITY`, 126, 1746,
          '750 21px "PingFang SC", sans-serif', "#60778d");
        drawText(ctx, data.disclaimer, 86, 1842,
          '700 19px "PingFang SC", sans-serif', "#72879a");
        return canvas;
      };

      button.onclick = () => {
        status.textContent = "正在生成 1080 × 1920 PNG…";
        const canvas = drawPoster();
        canvas.toBlob((blob) => {
          if (!blob) {
            status.textContent = "生成失败，请刷新页面后重试。";
            return;
          }
          const link = document.createElement("a");
          const url = URL.createObjectURL(blob);
          link.href = url;
          link.download = String(data.file_name || "FANGZHENG_AI_荣誉档案.png");
          link.click();
          setTimeout(() => URL.revokeObjectURL(url), 1000);
          status.textContent = "已生成竖版海报，可以去发抖音了。";
        }, "image/png");
      };
    }
    """,
)


def show_metric_tool_result(result: MetricToolResult) -> None:
    """Display a routed Python calculation with inputs and provenance."""
    st.markdown("#### Python 财务计算工具")
    if not result["is_available"]:
        st.warning(result["messages"][0])
        return

    st.success(f"{result['label']}: {result['display_value']}")
    st.markdown(f"**计算公式：** {result['formula']}")
    for item in result["inputs"]:
        st.markdown(f"- {item['label']}: {item['display_value']}")
    for message in result["messages"]:
        st.caption(message)
    source_pages = result.get("source_pages", [])
    page_text = "、".join(str(page) for page in source_pages)
    if not page_text:
        page_text = str(result["source_page"])
    st.caption(
        "本结果由 Python 确定性计算。证据来源：PDF 第 "
        f"{page_text} 页。"
    )


def _statement_page_label(figures: Mapping[str, object]) -> str:
    """Format a single PDF page or an inclusive statement page range."""
    start_page = int(figures["page_number"])
    end_page = int(figures.get("end_page_number", start_page))
    if start_page == end_page:
        return str(start_page)
    return f"{start_page}–{end_page}"


def show_route_decision(decision: RouteDecision) -> None:
    """Show which workflow the router selected and why."""
    st.markdown("#### Agent 任务路由")
    st.info(f"已选择工作流：{decision['label']}")
    st.caption(decision["reason"])
    st.markdown(" → ".join(decision["roles"]))
    trigger_text = decision["matched_trigger"] or "直接检索"
    st.caption(
        f"路由触发词：{trigger_text}。证据检索深度："
        f"{decision['top_k']} 个片段；回答证据上限："
        f"{decision['max_evidence']} 条；反方证据上限："
        f"{decision['max_challenges']} 条。"
    )


def show_escalation_decision(decision: EscalationDecision) -> None:
    """Explain whether post-retrieval signals increased analysis depth."""
    st.markdown("#### Agent 动态升级")
    if decision["escalated"]:
        st.warning(decision["summary"])
    elif decision["signals"]:
        st.warning(decision["summary"])
    else:
        st.success(decision["summary"])

    for signal in decision["signals"]:
        st.markdown(f"- {signal}")

    if decision["escalated"]:
        route = decision["route"]
        st.markdown(f"**升级后的工作流：** {route['label']}")
        st.markdown(" → ".join(route["roles"]))
        st.caption(
            f"检索范围已扩大至 {route['top_k']} 个片段；回答证据上限 "
            f"{route['max_evidence']} 条；反方证据上限 "
            f"{route['max_challenges']} 条。"
        )


def _show_trace_steps(steps: list[AgentTraceStep]) -> None:
    """Display compact role handoffs without hiding their source pages."""
    for step in steps:
        st.markdown(
            f"**{step['sequence']}. {step['role']} — "
            f"{step['status']}**"
        )
        st.caption(step["task"])
        st.write(step["output"])
        if step["source_pages"]:
            page_text = ", ".join(
                str(page) for page in step["source_pages"]
            )
            st.caption(f"PDF 证据页码：{page_text}。")


def show_agent_trace(
    initial_run: AgentWorkflowRun,
    final_run: AgentWorkflowRun,
    escalated: bool,
) -> None:
    """Show the initial and, when needed, escalated Agent handoffs."""
    st.markdown("#### 多 Agent 协调执行轨迹")
    with st.expander("初始 Agent 执行", expanded=False):
        _show_trace_steps(initial_run["trace"])

    if escalated:
        with st.expander(
            "升级后的 Agent 执行",
            expanded=False,
        ):
            _show_trace_steps(final_run["trace"])


def run_uploaded_qa_benchmark(
    pages: list[ExtractedPage],
) -> tuple[list[BenchmarkCaseResult], BenchmarkSummary]:
    """Run the human-checked Tesco Q&A cases against uploaded pages."""
    chunks = chunk_report_pages(pages)
    income_figures = find_income_statement_figures(
        (page["page_number"], page["text"]) for page in pages
    )
    balance_figures = find_balance_sheet_figures(
        (page["page_number"], page["text"]) for page in pages
    )
    results = evaluate_benchmark(
        cases=load_benchmark_cases(),
        chunks=chunks,
        income_figures=income_figures,
        balance_figures=balance_figures,
    )
    return results, summarise_benchmark(results)


def show_qa_benchmark_results(
    results: list[BenchmarkCaseResult],
    summary: BenchmarkSummary,
) -> None:
    """Show measured quality and failed cases without hiding weaknesses."""
    case_column, check_column, route_column, page_column = st.columns(4)
    case_column.metric(
        "通过案例",
        f"{summary['passed_cases']}/{summary['total_cases']}",
    )
    check_column.metric(
        "检查通过率",
        f"{summary['check_pass_rate']:.1%}",
    )
    route_column.metric(
        "路由准确率",
        f"{summary['route_accuracy']:.1%}",
    )
    page_column.metric(
        "关键页命中率",
        f"{summary['retrieval_page_hit_rate']:.1%}",
    )

    metric_column, escalation_column, refusal_column = st.columns(3)
    metric_column.metric(
        "指标计算准确率",
        f"{summary['metric_accuracy']:.1%}",
    )
    escalation_column.metric(
        "动态升级准确率",
        f"{summary['escalation_accuracy']:.1%}",
    )
    refusal_column.metric(
        "安全拒答准确率",
        f"{summary['safe_refusal_accuracy']:.1%}",
    )

    failed_results = [
        result for result in results if not result["passed"]
    ]
    if not failed_results:
        st.success("所有人工定义的基准案例均已通过。")
        return

    st.warning(
        f"仍有 {len(failed_results)} 个基准案例存在已知缺口。"
        "系统会保留这些结果，以便衡量后续检索改动。"
    )
    with st.expander("已知质量缺口"):
        for result in failed_results:
            st.markdown(
                f"**{result['case_id']}: {result['question']}**"
            )
            for check in result["checks"]:
                if check["passed"]:
                    continue
                st.markdown(
                    f"- {check['name']}：预期 "
                    f"`{check['expected']}`，实际 "
                    f"`{check['actual']}`"
                )
            st.caption(result["notes"])


def show_verification_result(result: VerificationResult) -> None:
    """Display the deterministic output audit in a compact, readable form."""
    st.markdown("#### Verifier Agent 输出审计")
    if result["status"] == "rejected":
        st.error(result["summary"])
    elif result["status"] == "approved_with_caveats":
        st.warning(result["summary"])
    else:
        st.success(result["summary"])

    for check in result["checks"]:
        symbol = "✅" if check["passed"] else "❌"
        st.markdown(f"{symbol} **{check['name']}**")
        st.caption(check["detail"])
    st.caption(result["limitation"])


def show_llm_analyst_result(result: LLMAnalystRun) -> None:
    """Display only LLM output that passed all local guardrails."""
    st.markdown("#### LLM Agent 综合分析")
    if result["status"] == "disabled":
        st.info(result["summary"])
        return
    if result["status"] == "fallback":
        st.warning(result["summary"])
        if result["checks"]:
            with st.expander("LLM 安全保护检查"):
                for check in result["checks"]:
                    symbol = "✅" if check["passed"] else "❌"
                    st.markdown(f"{symbol} **{check['name']}**")
                    st.caption(check["detail"])
        return

    analysis = result["analysis"]
    assert analysis is not None
    st.success(result["summary"])
    st.caption(
        f"模型：{result['model']}。模型只接收已验证证据和 Python "
        "确定性计算结果，不会接收 API 密钥。"
    )
    st.info(analysis.conclusion)
    st.markdown("**综合证据要点**")
    for point in analysis.evidence_points:
        st.markdown(
            f"- {point.claim} **[PDF 第 {point.source_page} 页]**"
        )
        st.caption(f"原文依据：“{point.supporting_excerpt}”")
    st.caption(f"分析局限：{analysis.limitation}")

    with st.expander("LLM 安全保护检查"):
        for check in result["checks"]:
            symbol = "✅" if check["passed"] else "❌"
            st.markdown(f"{symbol} **{check['name']}**")
            st.caption(check["detail"])


def explain_net_profit_margin(margin: float) -> str:
    """Return a factual, rule-based explanation of the calculated margin."""
    if margin > 0:
        return (
            "公司实现盈利。每获得 1 元营业收入，约形成 "
            f"{margin:.1%} 的净利润。"
        )
    if margin < 0:
        return (
            "公司出现亏损，净亏损约相当于营业收入的 "
            f"{abs(margin):.1%}。"
        )
    return "公司处于盈亏平衡状态：净利润率为 0%。"


def explain_revenue_growth(growth: float) -> str:
    """Return a factual, rule-based explanation of revenue growth."""
    if growth > 0:
        return f"营业收入较上期增长 {growth:.1%}。"
    if growth < 0:
        return f"营业收入较上期下降 {abs(growth):.1%}。"
    return "营业收入与上期持平。"


def explain_current_ratio(ratio: float) -> str:
    """Return a factual, rule-based explanation of the current ratio."""
    if ratio > 1:
        return (
            f"流动资产是流动负债的 {ratio:.2f} 倍，"
            "报告日流动资产高于流动负债。"
        )
    if ratio < 1:
        return (
            f"流动资产是流动负债的 {ratio:.2f} 倍，"
            "报告日流动资产低于流动负债。"
        )
    return "报告日流动资产与流动负债相等。"


def explain_liabilities_to_assets_ratio(ratio: float) -> str:
    """Return a factual explanation of the liabilities-to-assets ratio."""
    if ratio > 1:
        return (
            f"总负债是总资产的 {ratio:.2f} 倍，"
            "高于企业报告的资产基础。"
        )
    return f"总负债约占总资产的 {ratio:.1%}。"


def read_uploaded_pdf(
    pdf_bytes: bytes,
    max_bytes: int,
) -> list[ExtractedPage]:
    """Parse one bounded PDF without retaining a second global cache copy."""
    return extract_pdf_pages(pdf_bytes, max_bytes=max_bytes)


def build_search_chunks(
    pages: list[ExtractedPage],
) -> list[ReportChunk]:
    """Build request-local chunks only when the user asks a question."""
    return chunk_report_pages(pages)


def _normalise_annual_report_parsed_artifact(
    value: object,
    *,
    expected_canonical_code: str,
) -> dict[str, object] | None:
    """Validate one compact, text-only annual-report session artifact."""
    if not isinstance(value, Mapping):
        return None
    canonical_code = value.get("canonical_code")
    source_fingerprint = value.get("source_fingerprint_sha256")
    source_key = value.get("source_key")
    name = value.get("name")
    raw_pages = value.get("pages")
    if (
        canonical_code != expected_canonical_code
        or not isinstance(source_fingerprint, str)
        or re.fullmatch(r"[0-9a-f]{64}", source_fingerprint) is None
        or not isinstance(source_key, str)
        or not source_key
        or not isinstance(name, str)
        or not name
        or not isinstance(raw_pages, list)
        or not raw_pages
        or len(raw_pages) > PDF_MAX_PAGES
    ):
        return None

    pages: list[ExtractedPage] = []
    text_characters = 0
    for expected_number, page in enumerate(raw_pages, start=1):
        if not isinstance(page, Mapping):
            return None
        page_number = page.get("page_number")
        page_text = page.get("text")
        if page_number != expected_number or not isinstance(page_text, str):
            return None
        text_characters += len(page_text)
        if text_characters > PDF_MAX_TEXT_CHARACTERS:
            return None
        pages.append({"page_number": page_number, "text": page_text})
    return {
        "canonical_code": canonical_code,
        "source_fingerprint_sha256": source_fingerprint,
        "source_key": source_key,
        "name": name,
        "pages": pages,
    }


def apply_product_theme() -> None:
    """Apply a restrained finance-and-technology visual system."""
    st.markdown(
        """
        <style>
        :root {
            --wfz-navy: #0a1930;
            --wfz-blue: #163d67;
            --wfz-teal: #0b8f8c;
            --wfz-gold: #c8a45d;
            --wfz-ink: #132238;
            --wfz-muted: #607087;
            --wfz-line: rgba(22, 61, 103, 0.12);
        }

        .stApp {
            background:
                radial-gradient(
                    circle at 12% 0%,
                    rgba(11, 143, 140, 0.09),
                    transparent 28rem
                ),
                radial-gradient(
                    circle at 92% 8%,
                    rgba(200, 164, 93, 0.11),
                    transparent 24rem
                ),
                #f6f8fb;
            color: var(--wfz-ink);
        }

        [data-testid="stHeader"] {
            background: transparent;
        }

        [data-testid="stToolbarActions"],
        #MainMenu,
        footer {
            visibility: hidden;
            height: 0;
        }

        [data-testid="stToolbar"] {
            visibility: visible;
            height: auto;
        }

        .block-container {
            max-width: 1180px;
            padding-top: 1.6rem;
            padding-bottom: 4rem;
        }

        .wfz-hero {
            position: relative;
            overflow: hidden;
            min-height: 420px;
            margin-bottom: 2.4rem;
            padding: 3.2rem 3.5rem;
            border: 1px solid rgba(255, 255, 255, 0.18);
            border-radius: 28px;
            background:
                linear-gradient(
                    125deg,
                    rgba(5, 20, 40, 0.98) 0%,
                    rgba(12, 48, 77, 0.97) 58%,
                    rgba(10, 91, 91, 0.94) 100%
                );
            box-shadow:
                0 30px 70px rgba(9, 30, 54, 0.20),
                inset 0 1px 0 rgba(255, 255, 255, 0.10);
            color: white;
        }

        .wfz-hero::before {
            content: "";
            position: absolute;
            width: 360px;
            height: 360px;
            top: -180px;
            right: -80px;
            border: 1px solid rgba(255, 255, 255, 0.16);
            border-radius: 50%;
            box-shadow:
                0 0 0 55px rgba(255, 255, 255, 0.025),
                0 0 0 110px rgba(255, 255, 255, 0.018);
        }

        .wfz-kicker {
            position: relative;
            z-index: 1;
            margin-bottom: 1.25rem;
            color: #91ded7;
            font-size: 0.76rem;
            font-weight: 750;
            letter-spacing: 0.18em;
        }

        .wfz-title {
            position: relative;
            z-index: 1;
            max-width: 780px;
            margin: 0;
            color: #ffffff;
            font-family:
                "Avenir Next", "Helvetica Neue", Arial, sans-serif;
            font-size: clamp(2.6rem, 6vw, 5.1rem);
            font-weight: 720;
            letter-spacing: -0.055em;
            line-height: 0.98;
        }

        .wfz-title span {
            color: #cdece9;
        }

        .wfz-subtitle {
            position: relative;
            z-index: 1;
            max-width: 680px;
            margin: 1.55rem 0 1.8rem;
            color: rgba(255, 255, 255, 0.76);
            font-size: 1.02rem;
            line-height: 1.7;
        }

        .wfz-badges {
            position: relative;
            z-index: 1;
            display: flex;
            flex-wrap: wrap;
            gap: 0.6rem;
            margin-bottom: 2rem;
        }

        .wfz-badge {
            padding: 0.5rem 0.82rem;
            border: 1px solid rgba(255, 255, 255, 0.15);
            border-radius: 999px;
            background: rgba(255, 255, 255, 0.08);
            color: rgba(255, 255, 255, 0.90);
            font-size: 0.76rem;
            font-weight: 600;
            backdrop-filter: blur(8px);
        }

        .wfz-author {
            position: relative;
            z-index: 1;
            display: inline-flex;
            align-items: center;
            gap: 0.8rem;
            padding: 0.72rem 1rem 0.72rem 0.74rem;
            border: 1px solid rgba(255, 255, 255, 0.17);
            border-radius: 16px;
            background: rgba(0, 0, 0, 0.13);
        }

        .wfz-monogram {
            display: grid;
            width: 42px;
            height: 42px;
            place-items: center;
            border-radius: 12px;
            background: linear-gradient(145deg, #d6b774, #a98542);
            color: #10243a;
            font-size: 0.78rem;
            font-weight: 800;
            letter-spacing: 0.04em;
        }

        .wfz-author-label {
            display: block;
            margin-bottom: 0.18rem;
            color: rgba(255, 255, 255, 0.52);
            font-size: 0.62rem;
            font-weight: 700;
            letter-spacing: 0.12em;
        }

        .wfz-author-name {
            color: white;
            font-size: 0.92rem;
            font-weight: 680;
            letter-spacing: 0.01em;
        }

        .wfz-section-label {
            display: inline-block;
            margin: 0.5rem 0 0.3rem;
            color: var(--wfz-teal);
            font-size: 0.7rem;
            font-weight: 800;
            letter-spacing: 0.15em;
        }

        h1, h2, h3, h4 {
            color: var(--wfz-navy);
            font-family:
                "Avenir Next", "Helvetica Neue", Arial, sans-serif;
            letter-spacing: -0.025em;
        }

        h2, h3 {
            padding-top: 0.35rem;
        }

        p, label, [data-testid="stCaptionContainer"] {
            color: var(--wfz-muted);
        }

        [data-testid="stForm"],
        [data-testid="stFileUploader"] {
            border: 1px solid var(--wfz-line);
            border-radius: 20px;
            background: rgba(255, 255, 255, 0.78);
            box-shadow: 0 12px 35px rgba(17, 49, 80, 0.06);
        }

        [data-testid="stForm"] {
            padding: 1.25rem;
        }

        [data-testid="stMetric"] {
            min-height: 128px;
            padding: 1.15rem 1.25rem;
            border: 1px solid var(--wfz-line);
            border-radius: 18px;
            background:
                linear-gradient(
                    145deg,
                    rgba(255, 255, 255, 0.98),
                    rgba(243, 248, 250, 0.92)
                );
            box-shadow: 0 12px 30px rgba(17, 49, 80, 0.07);
        }

        [data-testid="stMetricValue"] {
            color: var(--wfz-navy);
            font-weight: 720;
        }

        .stButton > button,
        .stDownloadButton > button,
        .stFormSubmitButton > button {
            min-height: 2.85rem;
            border: 0;
            border-radius: 12px;
            background: linear-gradient(
                105deg,
                var(--wfz-blue),
                var(--wfz-teal)
            );
            box-shadow: 0 9px 22px rgba(11, 101, 111, 0.18);
            color: white;
            font-weight: 700;
            transition:
                transform 160ms ease,
                box-shadow 160ms ease;
        }

        .stButton > button *,
        .stDownloadButton > button *,
        .stFormSubmitButton > button * {
            color: #ffffff !important;
            -webkit-text-fill-color: #ffffff !important;
            text-shadow: 0 1px 1px rgba(5, 20, 40, 0.18);
        }

        .stButton > button:hover,
        .stDownloadButton > button:hover,
        .stFormSubmitButton > button:hover {
            border: 0;
            color: #ffffff !important;
            transform: translateY(-1px);
            box-shadow: 0 12px 26px rgba(11, 101, 111, 0.25);
        }

        .stButton > button:focus-visible,
        .stDownloadButton > button:focus-visible,
        .stFormSubmitButton > button:focus-visible {
            outline: 3px solid rgba(200, 164, 93, 0.72);
            outline-offset: 3px;
        }

        .stButton > button:disabled,
        .stDownloadButton > button:disabled,
        .stFormSubmitButton > button:disabled {
            opacity: 0.68;
        }

        [data-testid="stAlert"],
        [data-testid="stExpander"] {
            border-radius: 15px;
        }

        hr {
            margin: 2.6rem 0;
            border-color: var(--wfz-line);
        }

        .wfz-footer {
            margin-top: 4rem;
            padding: 1.35rem 1.55rem;
            border-top: 1px solid var(--wfz-line);
            color: var(--wfz-muted);
            font-size: 0.78rem;
            letter-spacing: 0.02em;
            text-align: center;
        }

        .wfz-footer strong {
            color: var(--wfz-navy);
        }

        /* Institutional research-terminal shell. The original theme remains
           underneath as a safe fallback for older Streamlit versions. */
        .stApp {
            background:
                radial-gradient(
                    circle at 10% 0%,
                    rgba(0, 163, 154, 0.08),
                    transparent 28rem
                ),
                radial-gradient(
                    circle at 92% 8%,
                    rgba(212, 174, 98, 0.10),
                    transparent 24rem
                ),
                linear-gradient(180deg, #f8fafc 0%, #f3f6fa 100%);
            font-family:
                Inter, "SF Pro Display", "PingFang SC", "Microsoft YaHei",
                "Helvetica Neue", Arial, sans-serif;
        }

        [data-testid="stHeader"] {
            height: 3.2rem;
            background: rgba(248, 250, 252, 0.84);
            border-bottom: 1px solid rgba(22, 61, 103, 0.06);
            backdrop-filter: blur(16px);
        }

        /* The close and reopen controls must always remain discoverable. */
        [data-testid="stSidebarCollapseButton"] {
            visibility: visible !important;
            opacity: 1 !important;
        }

        [data-testid="stSidebarCollapseButton"] button,
        [data-testid="stSidebarCollapsedControl"] button,
        [data-testid="stExpandSidebarButton"] {
            width: 2.35rem;
            height: 2.35rem;
            border: 1px solid rgba(255, 255, 255, 0.12) !important;
            border-radius: 11px !important;
            background: rgba(255, 255, 255, 0.09) !important;
            box-shadow: 0 8px 22px rgba(2, 12, 25, 0.22) !important;
        }

        [data-testid="stSidebarCollapsedControl"] {
            position: fixed !important;
            top: 0.45rem !important;
            left: 0.65rem !important;
            z-index: 999999 !important;
            display: block !important;
            visibility: visible !important;
            opacity: 1 !important;
        }

        [data-testid="stExpandSidebarButton"] {
            position: fixed !important;
            top: 0.45rem !important;
            left: 0.65rem !important;
            z-index: 999999 !important;
            display: inline-flex !important;
            visibility: visible !important;
            opacity: 1 !important;
            border-color: rgba(7, 24, 46, 0.12) !important;
            background: #07182e !important;
        }

        [data-testid="stSidebarCollapsedControl"] button {
            border-color: rgba(7, 24, 46, 0.12) !important;
            background: #07182e !important;
        }

        [data-testid="stSidebarCollapsedControl"] span,
        [data-testid="stSidebarCollapseButton"] span,
        [data-testid="stExpandSidebarButton"] span {
            color: #ffffff !important;
        }

        section[data-testid="stSidebar"] {
            border-right: 1px solid rgba(255, 255, 255, 0.08);
            background:
                radial-gradient(
                    circle at 30% -5%,
                    rgba(0, 163, 154, 0.24),
                    transparent 18rem
                ),
                linear-gradient(180deg, #07182e 0%, #0a203b 100%);
            box-shadow: 18px 0 50px rgba(7, 24, 46, 0.12);
        }

        section[data-testid="stSidebar"] p,
        section[data-testid="stSidebar"] label,
        section[data-testid="stSidebar"] summary,
        section[data-testid="stSidebar"] [role="radiogroup"] span,
        section[data-testid="stSidebar"] [data-testid="stPageLink"] span,
        section[data-testid="stSidebar"] [data-testid="stPageLink"] p {
            color: #d9e5f2 !important;
            -webkit-text-fill-color: #d9e5f2 !important;
        }

        section[data-testid="stSidebar"]
        [data-testid="stCaptionContainer"] p {
            color: #aebfd0 !important;
            -webkit-text-fill-color: #aebfd0 !important;
        }

        section[data-testid="stSidebar"] [data-testid="stExpander"] {
            border-color: rgba(255, 255, 255, 0.12) !important;
            background: rgba(255, 255, 255, 0.035);
        }

        section[data-testid="stSidebar"] [data-testid="stPageLink"] a:hover,
        section[data-testid="stSidebar"] [data-testid="stPageLink"] a:focus-visible {
            background: rgba(77, 214, 202, 0.12) !important;
            outline-color: #71ded5 !important;
        }

        [data-testid="stSidebarHeader"] {
            min-height: 5.5rem;
            padding: 1.15rem 1rem 0.8rem;
            border-bottom: 1px solid rgba(255, 255, 255, 0.08);
        }

        [data-testid="stSidebarHeader"]::before {
            content: "FANGZHENG  AI";
            display: flex;
            align-items: center;
            min-height: 2.3rem;
            padding-left: 0.15rem;
            color: #ffffff;
            font-size: 0.82rem;
            font-weight: 800;
            letter-spacing: 0.16em;
        }

        [data-testid="stSidebarNav"] {
            padding: 1rem 0.7rem 1.5rem;
        }

        [data-testid="stNavSectionHeader"] p {
            margin-top: 0.7rem;
            color: #7790aa !important;
            font-size: 0.66rem;
            font-weight: 800;
            letter-spacing: 0.13em;
        }

        [data-testid="stSidebarNavLink"] {
            min-height: 2.65rem;
            margin: 0.18rem 0;
            border: 1px solid transparent;
            border-radius: 11px;
            transition:
                background 150ms ease,
                border-color 150ms ease,
                transform 150ms ease;
        }

        [data-testid="stSidebarNavLink"] p,
        [data-testid="stSidebarNavLink"] span {
            color: #d9e5f2 !important;
            font-size: 0.86rem;
            font-weight: 620;
        }

        [data-testid="stSidebarNavLink"]:hover {
            border-color: rgba(255, 255, 255, 0.08);
            background: rgba(255, 255, 255, 0.07);
            transform: translateX(2px);
        }

        [data-testid="stSidebarNavLink"][aria-current="page"],
        a[aria-current="page"] [data-testid="stSidebarNavLink"] {
            border-color: rgba(83, 220, 207, 0.22);
            background: linear-gradient(
                100deg,
                rgba(0, 163, 154, 0.28),
                rgba(255, 255, 255, 0.07)
            );
            box-shadow: inset 3px 0 0 #4dd6ca;
        }

        .wfz-hero-grid {
            position: relative;
            z-index: 1;
            display: grid;
            grid-template-columns: minmax(0, 1.45fr) minmax(250px, 0.7fr);
            gap: 2.8rem;
            align-items: center;
        }

        .wfz-terminal {
            position: relative;
            z-index: 1;
            overflow: hidden;
            padding: 1.1rem;
            border: 1px solid rgba(255, 255, 255, 0.14);
            border-radius: 21px;
            background: rgba(3, 15, 30, 0.38);
            box-shadow:
                0 24px 60px rgba(0, 0, 0, 0.22),
                inset 0 1px 0 rgba(255, 255, 255, 0.08);
            backdrop-filter: blur(18px);
        }

        .wfz-terminal-head {
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 0.15rem 0.15rem 0.9rem;
            color: rgba(255, 255, 255, 0.48);
            font-size: 0.63rem;
            font-weight: 750;
            letter-spacing: 0.13em;
        }

        .wfz-live {
            display: inline-flex;
            align-items: center;
            gap: 0.4rem;
            color: #8fe4dc;
        }

        .wfz-live::before {
            content: "";
            width: 0.48rem;
            height: 0.48rem;
            border-radius: 50%;
            background: #57d7ca;
            box-shadow: 0 0 0 0.22rem rgba(87, 215, 202, 0.13);
        }

        .wfz-terminal-row {
            display: grid;
            grid-template-columns: 2.2rem 1fr auto;
            gap: 0.75rem;
            align-items: center;
            margin-top: 0.58rem;
            padding: 0.8rem;
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 14px;
            background: rgba(255, 255, 255, 0.05);
        }

        .wfz-terminal-index {
            color: rgba(255, 255, 255, 0.32);
            font-size: 0.68rem;
            font-weight: 800;
        }

        .wfz-terminal-label {
            color: #ffffff;
            font-size: 0.79rem;
            font-weight: 650;
        }

        .wfz-terminal-detail {
            margin-top: 0.2rem;
            color: rgba(255, 255, 255, 0.45);
            font-size: 0.66rem;
        }

        .wfz-terminal-status {
            padding: 0.3rem 0.5rem;
            border-radius: 999px;
            background: rgba(87, 215, 202, 0.12);
            color: #8fe4dc;
            font-size: 0.58rem;
            font-weight: 800;
            letter-spacing: 0.08em;
        }

        .wfz-platform-hero {
            position: relative;
            overflow: hidden;
            margin-bottom: 1.7rem;
            padding: 4rem 3.8rem;
            border: 1px solid rgba(255, 255, 255, 0.18);
            border-radius: 32px;
            background:
                radial-gradient(
                    circle at 84% 4%,
                    rgba(93, 215, 204, 0.24),
                    transparent 22rem
                ),
                linear-gradient(135deg, #07172d 0%, #123a5b 58%, #0b7778 100%);
            box-shadow: 0 30px 72px rgba(7, 31, 55, 0.20);
        }

        .wfz-platform-hero::after {
            content: "";
            position: absolute;
            width: 330px;
            height: 330px;
            right: -95px;
            bottom: -180px;
            border: 1px solid rgba(255, 255, 255, 0.10);
            border-radius: 50%;
            box-shadow:
                0 0 0 58px rgba(255, 255, 255, 0.025),
                0 0 0 116px rgba(255, 255, 255, 0.018);
        }

        .wfz-platform-kicker {
            position: relative;
            z-index: 1;
            margin-bottom: 1.05rem;
            color: #8fe2db;
            font-size: 0.75rem;
            font-weight: 850;
            letter-spacing: 0.17em;
        }

        .wfz-platform-title {
            position: relative;
            z-index: 1;
            max-width: 900px;
            margin: 0;
            color: #ffffff;
            font-size: clamp(2.7rem, 5.9vw, 5rem);
            font-weight: 780;
            letter-spacing: -0.055em;
            line-height: 1.02;
        }

        .wfz-platform-title span {
            color: #bcece7;
        }

        .wfz-platform-subtitle {
            position: relative;
            z-index: 1;
            max-width: 760px;
            margin: 1.35rem 0 0;
            color: rgba(255, 255, 255, 0.72);
            font-size: 1.02rem;
            line-height: 1.75;
        }

        .wfz-module-card {
            position: relative;
            overflow: hidden;
            min-height: 300px;
            margin-bottom: 0.7rem;
            padding: 2rem;
            border: 1px solid rgba(22, 61, 103, 0.12);
            border-radius: 22px;
            background: rgba(255, 255, 255, 0.92);
            box-shadow: 0 20px 48px rgba(17, 49, 80, 0.09);
            transition: transform 180ms ease, box-shadow 180ms ease;
        }

        .wfz-module-card::after {
            position: absolute;
            right: 1.35rem;
            bottom: -0.42rem;
            color: rgba(21, 77, 105, 0.045);
            font-family: "Avenir Next", sans-serif;
            font-size: 7.4rem;
            font-weight: 900;
            line-height: 1;
        }

        .wfz-module-card--game::after {
            content: "01";
        }

        .wfz-module-card--research::after {
            content: "02";
        }

        .wfz-module-card:hover {
            transform: translateY(-3px);
            box-shadow: 0 28px 58px rgba(17, 49, 80, 0.13);
        }

        .wfz-module-card--game {
            background:
                linear-gradient(145deg, rgba(255,255,255,0.98), rgba(233,247,252,0.92));
        }

        .wfz-module-card--research {
            background:
                linear-gradient(145deg, rgba(255,255,255,0.98), rgba(239,244,251,0.92));
        }

        .wfz-module-number {
            color: #2c7ca2;
            font-size: 0.68rem;
            font-weight: 850;
            letter-spacing: 0.14em;
        }

        .wfz-module-card h2 {
            margin: 1.1rem 0 0.55rem;
            padding: 0;
            color: #102d4a;
            font-size: 1.7rem;
        }

        .wfz-module-card p {
            position: relative;
            z-index: 1;
            min-height: 4.7rem;
            margin: 0;
            color: #5f7185;
            font-size: 0.88rem;
            line-height: 1.7;
        }

        .wfz-module-path {
            position: relative;
            z-index: 1;
            margin-top: 1rem;
            padding-top: 0.9rem;
            border-top: 1px solid rgba(22, 61, 103, 0.10);
            color: #214b6d;
            font-size: 0.74rem;
            font-weight: 720;
            letter-spacing: 0.03em;
        }

        .wfz-learning-loop {
            display: grid;
            grid-template-columns: repeat(7, minmax(0, 1fr));
            gap: 0.65rem;
            margin: 1rem 0 1.4rem;
        }

        .wfz-learning-step {
            padding: 0.9rem 0.55rem;
            border: 1px solid rgba(22, 61, 103, 0.11);
            border-radius: 14px;
            background: rgba(255, 255, 255, 0.90);
            color: #1d4b6e;
            text-align: center;
            font-size: 0.79rem;
            font-weight: 760;
        }

        .wfz-learning-step--done {
            border-color: rgba(20, 143, 146, 0.18);
            background: rgba(224, 246, 243, 0.82);
            color: #176b70;
        }

        .wfz-learning-step--current {
            border-color: transparent;
            background: linear-gradient(135deg, #123d62, #0e9290);
            box-shadow: 0 12px 26px rgba(16, 86, 111, 0.18);
            color: #ffffff;
        }

        .wfz-learning-step--locked {
            border-style: dashed;
            background: rgba(244, 248, 250, 0.72);
            color: #8a9aa7;
        }

        .wfz-game-opening {
            position: relative;
            overflow: hidden;
            margin: 0.9rem 0 1.2rem;
            padding: 2.1rem 2.2rem;
            border: 1px solid rgba(31, 95, 122, 0.14);
            border-radius: 24px;
            background:
                radial-gradient(circle at 92% 8%, rgba(58, 185, 180, 0.18), transparent 18rem),
                linear-gradient(145deg, #ffffff 0%, #eaf6f8 100%);
            box-shadow: 0 22px 50px rgba(17, 49, 80, 0.10);
        }

        .wfz-game-opening::after {
            content: "01";
            position: absolute;
            right: 0.04em;
            bottom: -0.25em;
            color: rgba(20, 94, 120, 0.055);
            font-family: "Avenir Next", sans-serif;
            font-size: 11rem;
            font-weight: 900;
            line-height: 1;
        }

        .wfz-game-opening-kicker {
            position: relative;
            z-index: 1;
            color: #0a8588;
            font-size: 0.7rem;
            font-weight: 850;
            letter-spacing: 0.15em;
        }

        .wfz-game-opening h2 {
            position: relative;
            z-index: 1;
            margin: 0.75rem 0 0.8rem;
            color: #102f52;
            font-size: clamp(1.7rem, 3.2vw, 2.65rem);
            line-height: 1.12;
        }

        .wfz-game-opening p {
            position: relative;
            z-index: 1;
            max-width: 780px;
            margin: 0;
            color: #46677e;
            font-size: 0.94rem;
            line-height: 1.82;
        }

        .wfz-game-taunt {
            position: relative;
            z-index: 1;
            display: inline-block;
            margin-top: 1.15rem;
            padding: 0.55rem 0.8rem;
            border: 1px solid rgba(10, 133, 136, 0.16);
            border-radius: 999px;
            background: rgba(255, 255, 255, 0.66);
            color: #176a78;
            font-size: 0.76rem;
            font-weight: 760;
        }

        .wfz-home-note {
            display: grid;
            grid-template-columns: auto 1fr;
            gap: 0.95rem;
            align-items: start;
            margin: 1.15rem 0 0.4rem;
            padding: 1.2rem 1.35rem;
            border: 1px solid rgba(27, 86, 116, 0.11);
            border-radius: 18px;
            background: rgba(237, 247, 249, 0.76);
            color: #49687d;
            font-size: 0.84rem;
            line-height: 1.72;
        }

        .wfz-home-note strong {
            color: #123d62;
        }

        .wfz-home-note-mark {
            color: #0d8d8d;
            font-size: 1.05rem;
            font-weight: 900;
        }

        .wfz-page-intro {
            margin-bottom: 1.7rem;
            padding: 1.55rem 1.7rem;
            border: 1px solid var(--wfz-line);
            border-radius: 20px;
            background:
                linear-gradient(
                    115deg,
                    rgba(255, 255, 255, 0.97),
                    rgba(240, 248, 249, 0.88)
                );
            box-shadow: 0 14px 38px rgba(17, 49, 80, 0.07);
        }

        .wfz-page-intro h1 {
            margin: 0.2rem 0 0.5rem;
            padding: 0;
            font-size: clamp(1.75rem, 3.2vw, 2.45rem);
            line-height: 1.12;
        }

        .wfz-page-intro p {
            max-width: 820px;
            margin: 0;
            color: var(--wfz-muted);
            font-size: 0.94rem;
            line-height: 1.65;
        }

        .wfz-capability-grid {
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 1rem;
            margin: 1rem 0 2rem;
        }

        .wfz-capability {
            min-height: 178px;
            padding: 1.35rem;
            border: 1px solid var(--wfz-line);
            border-radius: 18px;
            background: rgba(255, 255, 255, 0.88);
            box-shadow: 0 14px 34px rgba(17, 49, 80, 0.06);
        }

        .wfz-capability-number {
            color: var(--wfz-teal);
            font-size: 0.64rem;
            font-weight: 850;
            letter-spacing: 0.14em;
        }

        .wfz-capability h3 {
            margin: 1rem 0 0.55rem;
            padding: 0;
            font-size: 1.05rem;
        }

        .wfz-capability p {
            margin: 0;
            color: var(--wfz-muted);
            font-size: 0.82rem;
            line-height: 1.65;
        }

        .wfz-scope-grid {
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 1rem;
            margin: 1rem 0 1.2rem;
        }

        .wfz-scope-card {
            min-height: 236px;
            padding: 1.45rem;
            border: 1px solid var(--wfz-line);
            border-top: 4px solid var(--wfz-teal);
            border-radius: 19px;
            background: rgba(255, 255, 255, 0.90);
            box-shadow: 0 14px 34px rgba(17, 49, 80, 0.06);
        }

        .wfz-scope-card--verified {
            border-top-color: #c49a4b;
        }

        .wfz-scope-label {
            color: var(--wfz-teal);
            font-size: 0.65rem;
            font-weight: 850;
            letter-spacing: 0.14em;
        }

        .wfz-scope-card--verified .wfz-scope-label {
            color: #9a712a;
        }

        .wfz-scope-card h3 {
            margin: 0.8rem 0 0.55rem;
            padding: 0;
            font-size: 1.15rem;
        }

        .wfz-scope-stat {
            margin-bottom: 0.8rem;
            color: var(--wfz-navy);
            font-size: 0.95rem;
            font-weight: 780;
        }

        .wfz-scope-card p,
        .wfz-scope-names {
            margin: 0;
            color: var(--wfz-muted);
            font-size: 0.81rem;
            line-height: 1.65;
        }

        .wfz-scope-names {
            margin-top: 0.75rem;
            padding-top: 0.75rem;
            border-top: 1px solid var(--wfz-line);
        }

        .wfz-scope-boundary {
            grid-column: 1 / -1;
            display: grid;
            grid-template-columns: minmax(150px, 0.32fr) minmax(0, 1fr);
            gap: 1rem;
            align-items: center;
            padding: 1.05rem 1.3rem;
            border: 1px solid rgba(16, 45, 74, 0.12);
            border-radius: 16px;
            background: rgba(16, 45, 74, 0.045);
        }

        .wfz-scope-boundary strong {
            color: var(--wfz-navy);
            font-size: 0.82rem;
            letter-spacing: 0.04em;
        }

        .wfz-scope-boundary span {
            color: var(--wfz-muted);
            font-size: 0.78rem;
            line-height: 1.6;
        }

        .wfz-honour-archive {
            position: relative;
            overflow: hidden;
            margin: 1.2rem 0 1.5rem;
            padding: 2rem 2.2rem 1.25rem;
            border: 1px solid rgba(35, 82, 127, 0.15);
            border-radius: 24px;
            background:
                radial-gradient(
                    circle at 92% 6%,
                    rgba(24, 155, 174, 0.17),
                    transparent 22rem
                ),
                linear-gradient(145deg, #f8fbff 0%, #e9f4fb 56%, #e2eafa 100%);
            box-shadow: 0 26px 58px rgba(36, 74, 116, 0.13);
            color: #173653;
        }

        .wfz-honour-archive::after {
            content: "01";
            position: absolute;
            right: -0.02em;
            bottom: -0.2em;
            color: rgba(28, 91, 137, 0.055);
            font-family: "Avenir Next", sans-serif;
            font-size: 14rem;
            font-weight: 900;
            line-height: 1;
            pointer-events: none;
        }

        .wfz-honour-topline,
        .wfz-honour-footer {
            position: relative;
            z-index: 1;
            display: flex;
            justify-content: space-between;
            gap: 1rem;
            color: #4f728a;
            font-size: 0.68rem;
            font-weight: 780;
            letter-spacing: 0.12em;
        }

        .wfz-honour-seal {
            color: #0a828a;
        }

        .wfz-honour-grid {
            position: relative;
            z-index: 1;
            display: grid;
            grid-template-columns: minmax(0, 1.45fr) minmax(230px, 0.55fr);
            gap: 2rem;
            margin: 2.2rem 0 1.5rem;
        }

        .wfz-honour-kicker {
            color: #0a828a;
            font-size: 0.72rem;
            font-weight: 820;
            letter-spacing: 0.14em;
        }

        .wfz-honour-main h1 {
            margin: 0.55rem 0 1rem;
            color: #102f52;
            font-size: clamp(2.5rem, 5.5vw, 4.7rem);
            font-weight: 880;
            letter-spacing: -0.06em;
            line-height: 0.98;
        }

        .wfz-honour-main h1 span {
            color: #168f99;
        }

        .wfz-honour-story {
            max-width: 610px;
            margin: 0;
            color: #42647c;
            font-size: 0.9rem;
            line-height: 1.85;
        }

        .wfz-honour-name {
            margin-top: 1.5rem;
            padding-top: 1rem;
            border-top: 1px solid rgba(35, 82, 127, 0.13);
        }

        .wfz-honour-name small,
        .wfz-honour-meta span {
            display: block;
            color: #6b8396;
            font-size: 0.62rem;
            font-weight: 780;
            letter-spacing: 0.1em;
        }

        .wfz-honour-name strong {
            display: block;
            margin-top: 0.3rem;
            color: #102f52;
            font-size: 1.65rem;
            font-weight: 850;
        }

        .wfz-honour-rank {
            padding: 1.35rem;
            border: 1px solid rgba(255, 255, 255, 0.77);
            border-radius: 20px;
            background: rgba(255, 255, 255, 0.48);
            backdrop-filter: blur(10px);
        }

        .wfz-honour-rank-label {
            color: #4e7187;
            font-size: 0.68rem;
            font-weight: 780;
        }

        .wfz-honour-rank-number {
            margin: 0.3rem 0 0.8rem;
            color: #108f99;
            font-family: "Avenir Next", sans-serif;
            font-size: 5rem;
            font-weight: 900;
            line-height: 1;
            letter-spacing: -0.08em;
        }

        .wfz-honour-meta {
            display: grid;
            grid-template-columns: 1fr auto;
            gap: 0.8rem;
            align-items: end;
            padding: 0.8rem 0;
            border-top: 1px solid rgba(35, 82, 127, 0.11);
        }

        .wfz-honour-meta strong {
            color: #173653;
            font-family: "Avenir Next", sans-serif;
            font-size: 0.86rem;
            letter-spacing: 0.08em;
        }

        .wfz-honour-skills {
            position: relative;
            z-index: 1;
            display: flex;
            flex-wrap: wrap;
            gap: 0.55rem;
            margin-bottom: 1.3rem;
        }

        .wfz-honour-skill {
            padding: 0.48rem 0.72rem;
            border: 1px solid rgba(16, 143, 153, 0.19);
            border-radius: 999px;
            background: rgba(255, 255, 255, 0.54);
            color: #28647a;
            font-size: 0.7rem;
            font-weight: 720;
        }

        .wfz-honour-footer {
            padding-top: 1rem;
            border-top: 1px solid rgba(35, 82, 127, 0.12);
            font-size: 0.58rem;
            letter-spacing: 0.05em;
            line-height: 1.5;
        }

        [data-testid="stTextInputRootElement"],
        [data-testid="stTextAreaRootElement"],
        [data-baseweb="select"] > div {
            border-color: var(--wfz-line) !important;
            border-radius: 12px !important;
            background: rgba(255, 255, 255, 0.94) !important;
        }

        [data-testid="stVerticalBlockBorderWrapper"] {
            border-color: var(--wfz-line) !important;
            border-radius: 18px !important;
            background: rgba(255, 255, 255, 0.82);
            box-shadow: 0 12px 32px rgba(17, 49, 80, 0.05);
        }

        @media (max-width: 920px) {
            .wfz-hero-grid {
                grid-template-columns: 1fr;
            }

            .wfz-terminal {
                display: none;
            }

            .wfz-capability-grid {
                grid-template-columns: 1fr;
            }

            .wfz-learning-loop {
                grid-template-columns: repeat(7, minmax(118px, 1fr));
                overflow-x: auto;
                padding-bottom: 0.4rem;
            }

            .wfz-scope-grid,
            .wfz-scope-boundary {
                grid-template-columns: 1fr;
            }

            .wfz-honour-grid {
                grid-template-columns: 1fr;
            }
        }

        @media (max-width: 720px) {
            .block-container {
                padding-top: 0.8rem;
                padding-left: 1rem;
                padding-right: 1rem;
            }

            [data-testid="stHorizontalBlock"] {
                flex-direction: column;
                gap: 0.85rem;
            }

            [data-testid="column"] {
                width: 100% !important;
                min-width: 0 !important;
            }

            .wfz-hero {
                min-height: auto;
                padding: 2rem 1.4rem;
                border-radius: 22px;
            }

            .wfz-platform-hero {
                padding: 2rem 1.4rem;
                border-radius: 22px;
            }

            .wfz-platform-title {
                font-size: 2.45rem;
            }

            .wfz-game-opening {
                padding: 1.55rem 1.35rem;
                border-radius: 20px;
            }

            .wfz-game-opening::after {
                right: -0.04em;
                font-size: 8.5rem;
            }

            .wfz-title {
                font-size: 2.55rem;
            }

            .wfz-subtitle {
                font-size: 0.92rem;
            }

            .wfz-page-intro {
                padding: 1.25rem;
            }

            [data-testid="stSidebarCollapsedControl"] {
                top: 0.35rem !important;
                left: 0.45rem !important;
            }

            [data-testid="stExpandSidebarButton"] {
                top: 0.35rem !important;
                left: 0.45rem !important;
            }

            .wfz-honour-archive {
                padding: 1.4rem 1.15rem 1rem;
                border-radius: 20px;
            }

            .wfz-honour-topline,
            .wfz-honour-footer {
                flex-direction: column;
            }

            .wfz-honour-grid {
                gap: 1.2rem;
                margin: 1.5rem 0 1rem;
            }

            .wfz-honour-main h1 {
                font-size: 3rem;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
    device_preference = normalise_device_preference(
        st.session_state.get("_wfz_device_preference", "auto")
    )
    if device_preference == "mobile":
        st.markdown(
            """
            <style>
            /* A deliberately vertical canvas for phones, including when the
               visitor manually selects it from a wide desktop window. */
            .block-container {
                width: 100% !important;
                max-width: 540px !important;
                padding: 0.8rem 0.9rem 3.5rem !important;
            }

            [data-testid="stHorizontalBlock"] {
                flex-direction: column !important;
                gap: 0.85rem !important;
            }

            [data-testid="column"] {
                width: 100% !important;
                min-width: 0 !important;
            }

            .wfz-hero,
            .wfz-platform-hero,
            .wfz-page-intro,
            .wfz-game-opening {
                padding: 1.45rem 1.15rem !important;
                border-radius: 20px !important;
            }

            .wfz-hero-grid,
            .wfz-capability-grid,
            .wfz-scope-grid,
            .wfz-scope-boundary,
            .wfz-honour-grid {
                grid-template-columns: 1fr !important;
            }

            .wfz-terminal {
                display: none !important;
            }

            .wfz-honour-topline,
            .wfz-honour-footer {
                flex-direction: column !important;
            }

            .wfz-platform-title {
                font-size: clamp(2.2rem, 13vw, 3.5rem) !important;
            }

            .wfz-title {
                font-size: clamp(2.15rem, 12vw, 3.35rem) !important;
            }

            .wfz-learning-loop,
            .wfz-game-stepper {
                overflow-x: auto !important;
                overscroll-behavior-inline: contain;
            }

            .stButton > button,
            .stDownloadButton > button,
            .stFormSubmitButton > button {
                min-height: 3.15rem !important;
                touch-action: manipulation;
            }
            </style>
            """,
            unsafe_allow_html=True,
        )
    elif device_preference == "desktop":
        st.markdown(
            """
            <style>
            /* Manual desktop mode preserves the horizontal research canvas
               even in a narrow embedded browser. */
            .block-container {
                max-width: 1180px !important;
            }

            @media (max-width: 720px) {
                .block-container {
                    min-width: 900px;
                    padding-left: 1.2rem !important;
                    padding-right: 1.2rem !important;
                }

                [data-testid="stHorizontalBlock"] {
                    flex-direction: row !important;
                }

                [data-testid="column"] {
                    width: auto !important;
                    min-width: 0 !important;
                }

                .wfz-hero-grid {
                    grid-template-columns: minmax(0, 1.45fr) minmax(280px, 0.7fr) !important;
                }

                .wfz-capability-grid {
                    grid-template-columns: repeat(3, minmax(0, 1fr)) !important;
                }

                .wfz-scope-grid,
                .wfz-scope-boundary,
                .wfz-honour-grid {
                    grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
                }

                .wfz-honour-topline,
                .wfz-honour-footer {
                    flex-direction: row !important;
                }

                .wfz-terminal {
                    display: block !important;
                }
            }
            </style>
            """,
            unsafe_allow_html=True,
        )


def apply_cash_game_theme() -> None:
    """Turn the canonical game route into one responsive investigation set."""
    st.markdown(
        """
        <style>
        html,
        body,
        [data-testid="stAppViewContainer"],
        [data-testid="stMain"],
        .stApp {
            height: 100dvh !important;
            overflow: hidden !important;
            background:
                linear-gradient(rgba(124, 223, 229, 0.035) 1px, transparent 1px),
                linear-gradient(90deg, rgba(124, 223, 229, 0.035) 1px, transparent 1px),
                radial-gradient(circle at 82% 5%, rgba(31, 177, 187, 0.22), transparent 25rem),
                radial-gradient(circle at 8% 35%, rgba(49, 103, 175, 0.18), transparent 30rem),
                linear-gradient(145deg, #071526 0%, #0b2138 48%, #0b3142 100%) !important;
            background-size: 34px 34px, 34px 34px, auto, auto, auto !important;
            color: #eaf8fb !important;
        }

        html body section[data-testid="stSidebar"],
        html body [data-testid="stSidebar"],
        html body [data-testid="stHeader"],
        html body [data-testid="stSidebarCollapseButton"],
        html body [data-testid="stSidebarCollapsedControl"],
        html body [data-testid="stExpandSidebarButton"] {
            display: none !important;
            visibility: hidden !important;
            width: 0 !important;
            min-width: 0 !important;
            max-width: 0 !important;
            height: 0 !important;
            opacity: 0 !important;
            pointer-events: none !important;
        }

        [data-testid="stMainBlockContainer"],
        .block-container {
            box-sizing: border-box !important;
            width: 100% !important;
            max-width: none !important;
            height: 100dvh !important;
            padding: 0.65rem !important;
            overflow: hidden !important;
        }

        [data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] {
            gap: 0 !important;
        }

        .wfz-game-screen,
        .st-key-cash_game_shell {
            position: relative;
        }

        .st-key-cash_game_shell {
            box-sizing: border-box;
            flex: 0 0 calc(100dvh - 1.3rem);
            width: 100%;
            height: calc(100dvh - 1.3rem);
            min-height: 0;
            overflow: hidden;
            padding: 1.15rem 1.15rem 1.35rem;
            border: 1px solid rgba(130, 225, 229, 0.16);
            border-radius: 30px;
            background:
                radial-gradient(circle at 95% 0%, rgba(60, 201, 207, 0.13), transparent 23rem),
                linear-gradient(155deg, rgba(9, 28, 48, 0.94), rgba(8, 38, 53, 0.91));
            box-shadow:
                0 34px 90px rgba(0, 6, 16, 0.42),
                inset 0 1px 0 rgba(255, 255, 255, 0.06);
        }

        .st-key-cash_game_shell::before {
            content: "";
            position: absolute;
            inset: 0;
            pointer-events: none;
            background: linear-gradient(120deg, transparent 0 55%, rgba(143, 235, 232, 0.025) 55% 56%, transparent 56%);
        }

        .wfz-game-screen {
            position: relative;
            z-index: 50;
            overflow: hidden;
            margin-bottom: 0.75rem;
            border: 1px solid rgba(135, 228, 231, 0.17);
            border-radius: 24px;
            background:
                radial-gradient(circle at 91% 6%, rgba(78, 214, 215, 0.14), transparent 22rem),
                linear-gradient(145deg, rgba(13, 39, 62, 0.97), rgba(9, 29, 47, 0.94));
            box-shadow: 0 24px 52px rgba(0, 8, 19, 0.28);
        }

        .wfz-game-screen--intake {
            margin-bottom: 0;
            border-radius: 18px 18px 0 0;
            background: rgba(3, 16, 28, 0.86);
            box-shadow: none;
        }

        .wfz-game-screen--intake .wfz-game-hud-item {
            display: none;
        }

        .wfz-game-commandbar {
            display: flex;
            justify-content: space-between;
            gap: 1rem;
            align-items: center;
            padding: 0.48rem 0.75rem;
            border-bottom: 1px solid rgba(143, 227, 229, 0.10);
            background: rgba(4, 17, 31, 0.48);
        }

        .wfz-game-case-mark small,
        .wfz-game-hud-item small {
            display: block;
            margin-bottom: 0.28rem;
            color: #7091a7;
            font-size: 0.58rem;
            font-weight: 820;
            letter-spacing: 0.13em;
            text-transform: uppercase;
        }

        .wfz-game-case-mark strong {
            color: #eefcff;
            font-size: 0.96rem;
            font-weight: 840;
            letter-spacing: 0.035em;
        }

        .wfz-game-hud {
            display: flex;
            flex-wrap: wrap;
            justify-content: flex-end;
            gap: 0.55rem;
            align-items: center;
        }

        .wfz-game-hud-item,
        .wfz-game-save-state {
            min-width: 104px;
            padding: 0.55rem 0.72rem;
            border: 1px solid rgba(136, 227, 229, 0.11);
            border-radius: 12px;
            background: rgba(255, 255, 255, 0.035);
        }

        .wfz-game-hud-item strong {
            display: block;
            color: #dff8fa;
            font-size: 0.74rem;
        }

        .wfz-game-save-state {
            min-width: auto;
            color: #9fe8df;
            font-size: 0.67rem;
            font-weight: 730;
        }

        .wfz-game-save-state span {
            display: inline-block;
            width: 0.45rem;
            height: 0.45rem;
            margin-right: 0.35rem;
            border-radius: 50%;
            background: #66e0cf;
            box-shadow: 0 0 0 0.2rem rgba(102, 224, 207, 0.11);
        }

        .wfz-game-lives {
            display: flex !important;
            gap: 0.32rem;
            align-items: center;
            min-height: 0.9rem;
        }

        .wfz-game-life {
            display: inline-block;
            width: 0.57rem;
            height: 0.57rem;
            border: 1px solid #62798b;
            border-radius: 50%;
            background: transparent;
        }

        .wfz-game-life--live {
            border-color: #71e2d3;
            background: #71e2d3;
            box-shadow: 0 0 0.55rem rgba(113, 226, 211, 0.45);
        }

        .wfz-learning-loop {
            display: grid;
            grid-template-columns: repeat(9, minmax(88px, 1fr));
            gap: 0.34rem;
            margin: 0;
            padding: 0.34rem 0.55rem;
            overflow-x: auto;
            border-bottom: 1px solid rgba(143, 227, 229, 0.09);
            background: rgba(2, 15, 27, 0.36);
            scrollbar-width: thin;
        }

        .wfz-learning-step {
            display: grid;
            grid-template-columns: auto 1fr;
            gap: 0.12rem 0.5rem;
            align-items: center;
            min-width: 0;
            padding: 0.36rem 0.42rem;
            border: 1px solid rgba(133, 215, 220, 0.10);
            border-radius: 12px;
            background: rgba(255, 255, 255, 0.025);
            color: #7690a2;
            text-align: left;
        }

        .wfz-learning-step span {
            grid-row: 1 / 3;
            color: #48697f;
            font-size: 0.68rem;
            font-weight: 900;
        }

        .wfz-learning-step strong {
            overflow: hidden;
            color: inherit;
            font-size: 0.69rem;
            text-overflow: ellipsis;
            white-space: nowrap;
        }

        .wfz-learning-step small {
            color: inherit;
            font-size: 0.54rem;
            font-weight: 720;
            letter-spacing: 0.06em;
        }

        .wfz-learning-step--done {
            border-color: rgba(86, 193, 181, 0.18);
            background: rgba(43, 140, 139, 0.09);
            color: #73c9c2;
        }

        .wfz-learning-step--current {
            border-color: rgba(122, 232, 226, 0.42);
            background: linear-gradient(135deg, rgba(29, 108, 143, 0.72), rgba(18, 144, 145, 0.63));
            box-shadow: 0 10px 24px rgba(0, 12, 27, 0.22), inset 0 1px 0 rgba(255, 255, 255, 0.09);
            color: #ffffff;
        }

        .wfz-learning-step--current span {
            color: #b9f5ef;
        }

        .wfz-learning-step--locked {
            border-style: solid;
            background: rgba(255, 255, 255, 0.018);
            color: #5b7182;
        }

        .wfz-game-screen[data-mentor-step="1"] { --mentor-accent: #7fd8f5; }
        .wfz-game-screen[data-mentor-step="2"] { --mentor-accent: #a8c7ff; }
        .wfz-game-screen[data-mentor-step="3"] { --mentor-accent: #51ddd4; }
        .wfz-game-screen[data-mentor-step="4"] { --mentor-accent: #d487a7; }
        .wfz-game-screen[data-mentor-step="5"] { --mentor-accent: #e7d1a8; }
        .wfz-game-screen[data-mentor-step="6"] { --mentor-accent: #9cb4d8; }
        .wfz-game-screen[data-mentor-step="7"] { --mentor-accent: #78b69b; }
        .wfz-game-screen[data-mentor-step="8"] { --mentor-accent: #d7ab5c; }
        .wfz-game-screen[data-mentor-step="9"] { --mentor-accent: #a7d7ff; }

        .wfz-keepsake-inventory {
            display: grid;
            grid-template-columns: auto auto minmax(0, 1fr);
            gap: 0.45rem;
            align-items: center;
            padding: 0.28rem 0.62rem;
            border-bottom: 1px solid rgba(143, 227, 229, 0.08);
            background: rgba(1, 13, 24, 0.54);
        }

        .wfz-keepsake-inventory > strong {
            color: #d8f4f4;
            font-size: 0.62rem;
            letter-spacing: 0.08em;
        }

        .wfz-keepsake-inventory > em {
            color: #68899d;
            font-size: 0.58rem;
            font-style: normal;
            white-space: nowrap;
        }

        .wfz-keepsake-slots {
            display: grid;
            grid-template-columns: repeat(9, minmax(52px, 1fr));
            gap: 0.25rem;
            min-width: 0;
        }

        .wfz-keepsake-slot {
            display: grid;
            grid-template-columns: auto 1fr;
            gap: 0 0.24rem;
            align-items: center;
            min-width: 0;
            padding: 0.18rem 0.3rem;
            border: 1px dashed rgba(126, 173, 191, 0.14);
            border-radius: 8px;
            color: #516c7d;
            background: rgba(255, 255, 255, 0.018);
        }

        .wfz-keepsake-slot > span {
            grid-row: 1 / 3;
            color: inherit;
            font-size: 0.88rem;
        }

        .wfz-keepsake-slot > small,
        .wfz-keepsake-slot > b {
            overflow: hidden;
            color: inherit;
            font-size: 0.48rem;
            line-height: 1.05;
            text-overflow: ellipsis;
            white-space: nowrap;
        }

        .wfz-keepsake-slot--owned {
            border-style: solid;
            border-color: color-mix(in srgb, var(--mentor-accent) 45%, transparent);
            color: #bce9e5;
            background: rgba(60, 173, 167, 0.075);
        }

        .wfz-keepsake-slot--used {
            border-style: solid;
            border-color: rgba(217, 174, 103, 0.28);
            color: #b89f78;
            background: rgba(184, 128, 57, 0.07);
            filter: saturate(0.68);
        }

        .wfz-keepsake-slot--current {
            box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--mentor-accent) 36%, transparent);
        }

        .wfz-game-scene-heading {
            display: grid;
            grid-template-columns: auto minmax(0, 1fr) minmax(205px, 265px);
            gap: 0.8rem;
            align-items: center;
            padding: 0.5rem 0.75rem 0.32rem;
        }

        .wfz-scene-mentor {
            display: grid;
            grid-template-columns: 130px minmax(0, 1fr);
            gap: 0.55rem;
            align-items: center;
            min-width: 0;
            padding: 0.28rem 0.4rem;
            border: 1px solid color-mix(in srgb, var(--mentor-accent) 26%, transparent);
            border-radius: 13px;
            background: linear-gradient(135deg, rgba(255,255,255,0.055), rgba(255,255,255,0.012));
        }

        .wfz-scene-mentor-portrait {
            width: 130px;
            height: 74px;
            border: 1px solid color-mix(in srgb, var(--mentor-accent) 46%, transparent);
            border-radius: 10px;
            background-image: url("/app/static/cash-game-character-roster-v1.png");
            background-repeat: no-repeat;
            background-position:
                calc(var(--mentor-col) * 50%) calc(var(--mentor-row) * 50%);
            background-size: 300% 300%;
            box-shadow: 0 8px 18px rgba(0, 7, 18, 0.28);
        }

        .wfz-scene-mentor small,
        .wfz-scene-mentor strong,
        .wfz-scene-mentor span {
            display: block;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
        }

        .wfz-scene-mentor small {
            color: var(--mentor-accent);
            font-size: 0.48rem;
            font-weight: 820;
            letter-spacing: 0.08em;
        }

        .wfz-scene-mentor strong {
            margin: 0.1rem 0;
            color: #f1fcff;
            font-size: 0.92rem;
        }

        .wfz-scene-mentor span {
            color: #88a7b7;
            font-size: 0.62rem;
        }

        .wfz-game-screen--intake > .wfz-scene-mentor {
            position: relative;
            z-index: 3;
            width: min(330px, calc(100% - 1.5rem));
            margin: 0.45rem 0.75rem 0.55rem auto;
        }

        .wfz-game-screen[data-mentor-step="2"] .wfz-game-scene-heading,
        .wfz-game-screen[data-mentor-step="5"] .wfz-game-scene-heading,
        .wfz-game-screen[data-mentor-step="8"] .wfz-game-scene-heading {
            grid-template-columns: minmax(205px, 265px) auto minmax(0, 1fr);
        }

        .wfz-game-screen[data-mentor-step="2"] .wfz-scene-mentor,
        .wfz-game-screen[data-mentor-step="5"] .wfz-scene-mentor,
        .wfz-game-screen[data-mentor-step="8"] .wfz-scene-mentor {
            order: -1;
        }

        .wfz-game-screen[data-mentor-step="3"] .wfz-scene-mentor,
        .wfz-game-screen[data-mentor-step="6"] .wfz-scene-mentor,
        .wfz-game-screen[data-mentor-step="9"] .wfz-scene-mentor {
            grid-template-columns: 130px minmax(0, 1fr);
        }

        .wfz-game-screen[data-mentor-step="3"] .wfz-scene-mentor-portrait,
        .wfz-game-screen[data-mentor-step="6"] .wfz-scene-mentor-portrait,
        .wfz-game-screen[data-mentor-step="9"] .wfz-scene-mentor-portrait {
            width: 130px;
            border-radius: 28px 10px 28px 10px;
        }

        .st-key-cash_game_shell:has([data-mentor-step="2"])
        .st-key-cash_game_scene_content,
        .st-key-cash_game_shell:has([data-mentor-step="5"])
        .st-key-cash_game_scene_content,
        .st-key-cash_game_shell:has([data-mentor-step="8"])
        .st-key-cash_game_scene_content {
            background-image: radial-gradient(circle at 12% 18%, rgba(119, 136, 220, 0.075), transparent 34%);
        }

        .st-key-cash_game_shell:has([data-mentor-step="3"])
        .st-key-cash_game_scene_content,
        .st-key-cash_game_shell:has([data-mentor-step="6"])
        .st-key-cash_game_scene_content,
        .st-key-cash_game_shell:has([data-mentor-step="9"])
        .st-key-cash_game_scene_content {
            background-image: linear-gradient(115deg, rgba(25, 94, 96, 0.055), transparent 42%, rgba(155, 114, 60, 0.045));
        }

        .wfz-game-scene-number {
            padding: 0.4rem 0.55rem;
            border: 1px solid rgba(127, 226, 225, 0.22);
            border-radius: 10px;
            background: rgba(46, 170, 171, 0.10);
            color: #87e3dd;
            font-size: 0.64rem;
            font-weight: 850;
            letter-spacing: 0.12em;
            white-space: nowrap;
        }

        .wfz-game-location {
            margin-bottom: 0.35rem;
            color: #5f8399;
            font-size: 0.62rem;
            font-weight: 820;
            letter-spacing: 0.14em;
        }

        .wfz-game-scene-heading h1 {
            margin: 0;
            color: #effcff !important;
            font-size: clamp(1.25rem, 2.2vw, 1.72rem);
            letter-spacing: -0.045em;
            line-height: 1.06;
        }

        .wfz-game-scene-heading p {
            max-width: 820px;
            margin: 0.35rem 0 0;
            color: #9bb4c3 !important;
            font-size: 0.72rem;
            line-height: 1.45;
        }

        .wfz-game-director-line {
            display: grid;
            grid-template-columns: auto 1fr;
            gap: 0.8rem;
            align-items: center;
            margin: 0 0.75rem 0.48rem;
            padding: 0.38rem 0.55rem;
            border-left: 3px solid var(--mentor-accent, #4fd4ca);
            background: rgba(75, 193, 190, 0.075);
        }

        .wfz-game-director-line span {
            color: var(--mentor-accent, #75d9d2);
            font-size: 0.65rem;
            font-weight: 850;
            letter-spacing: 0.08em;
            white-space: nowrap;
        }

        .wfz-game-director-line p {
            margin: 0;
            color: #c6dde3 !important;
            font-size: 0.68rem;
            line-height: 1.4;
        }

        .wfz-game-exit {
            display: inline-flex;
            align-items: center;
            justify-content: center;
            min-height: 2.1rem;
            padding: 0.38rem 0.72rem;
            border: 1px solid rgba(142, 226, 228, 0.16);
            border-radius: 999px;
            color: #9fc7d1 !important;
            background: rgba(255, 255, 255, 0.035);
            font-size: 0.64rem;
            font-weight: 760;
            text-decoration: none !important;
            white-space: nowrap;
        }

        .wfz-game-exit:hover {
            border-color: rgba(126, 233, 226, 0.4);
            color: #ecfdff !important;
            background: rgba(56, 172, 174, 0.12);
        }

        .st-key-cash_game_scene_content {
            position: relative;
            box-sizing: border-box;
            flex: 1 1 0;
            height: 100%;
            min-height: 13rem;
            overflow-x: hidden;
            overflow-y: auto;
            overscroll-behavior: contain;
            padding: 0.2rem 0.25rem 0;
            scrollbar-gutter: stable;
            scrollbar-width: thin;
            scrollbar-color: rgba(92, 213, 207, 0.45) transparent;
        }

        .st-key-cash_game_shell
        > [data-testid="stLayoutWrapper"]:has(> .st-key-cash_game_scene_content) {
            flex: 1 1 0 !important;
            min-height: 0 !important;
            overflow: hidden;
        }

        .st-key-cash_game_shell:has(.wfz-game-screen--intake)
        .st-key-cash_game_scene_content {
            flex-basis: 0;
            height: 100%;
            min-height: 0;
            overflow: hidden;
            padding: 0;
            border: 1px solid rgba(135, 228, 231, 0.17);
            border-top: 0;
            border-radius: 0 0 24px 24px;
            background: #071727;
        }

        .st-key-cash_game_shell:has(.wfz-game-screen--intake)
        .wfz-game-shell-footer {
            display: none;
        }

        .wfz-intake-scene {
            position: absolute;
            z-index: 0;
            inset: 0;
            overflow: hidden;
            background:
                linear-gradient(90deg, rgba(2, 10, 20, 0.18), transparent 42%, rgba(1, 8, 16, 0.04)),
                linear-gradient(0deg, rgba(2, 11, 22, 0.74), transparent 46%),
                url("/app/static/cash-game-office-v1.png") center 42% / cover no-repeat;
        }

        .st-key-cash_game_scene_content:has(.wfz-intake-scene)
        .stElementContainer:has(.wfz-intake-scene),
        .st-key-cash_game_scene_content:has(.wfz-intake-scene)
        .stHtml:has(.wfz-intake-scene) {
            position: absolute !important;
            inset: 0 !important;
            width: 100% !important;
            height: 100% !important;
        }

        .wfz-intake-vignette {
            position: absolute;
            inset: 0;
            pointer-events: none;
            box-shadow:
                inset 0 0 8rem rgba(0, 9, 20, 0.46),
                inset 0 -10rem 12rem rgba(0, 8, 17, 0.54);
        }

        .wfz-intake-mission {
            position: absolute;
            top: 1.15rem;
            left: 1.25rem;
            width: min(28rem, 45%);
            padding: 0.9rem 1rem;
            border: 1px solid rgba(130, 225, 229, 0.25);
            border-radius: 15px;
            background: rgba(3, 17, 30, 0.77);
            backdrop-filter: blur(16px);
            box-shadow: 0 16px 42px rgba(0, 7, 16, 0.28);
        }

        .wfz-intake-mission span,
        .wfz-intake-dialogue small {
            display: block;
            color: #76ddd7;
            font-size: 0.59rem;
            font-weight: 850;
            letter-spacing: 0.13em;
        }

        .wfz-intake-mission strong {
            display: block;
            margin-top: 0.22rem;
            color: #f2fdff;
            font-size: clamp(1.15rem, 2.2vw, 1.8rem);
        }

        .wfz-intake-mission p,
        .wfz-intake-dialogue p {
            margin: 0.25rem 0 0;
            color: #b7ced8 !important;
            font-size: 0.72rem;
            line-height: 1.55;
        }

        .wfz-intake-objectives {
            position: absolute;
            top: 1.15rem;
            right: 1.2rem;
            display: flex;
            gap: 0.45rem;
        }

        .wfz-intake-objectives span {
            padding: 0.42rem 0.65rem;
            border: 1px solid rgba(141, 229, 231, 0.18);
            border-radius: 999px;
            color: #c6e6ea;
            background: rgba(3, 17, 30, 0.62);
            backdrop-filter: blur(12px);
            font-size: 0.59rem;
            font-weight: 720;
        }

        .wfz-intake-dialogue {
            position: absolute;
            z-index: 2;
            right: 3.25%;
            bottom: 2.2rem;
            width: min(30rem, 38%);
            padding: 0.85rem 1rem;
            border-left: 3px solid #61d8cf;
            border-radius: 4px 15px 15px 4px;
            background: rgba(3, 16, 29, 0.82);
            backdrop-filter: blur(16px);
            box-shadow: 0 18px 46px rgba(0, 6, 15, 0.35);
        }

        .wfz-intake-dialogue strong {
            display: block;
            margin-top: 0.22rem;
            color: #f2fdff;
            font-size: 0.92rem;
        }

        .st-key-cash_office_scene {
            position: relative;
            flex: 0 0 clamp(15rem, 38vh, 17rem) !important;
            height: clamp(15rem, 38vh, 17rem) !important;
            min-height: clamp(15rem, 38vh, 17rem) !important;
            overflow: hidden;
            margin: 0.15rem 0 0.85rem;
            border: 1px solid rgba(139, 229, 231, 0.18);
            border-radius: 20px;
            background:
                linear-gradient(90deg, rgba(2, 12, 23, 0.34), transparent 38%),
                url("/app/static/cash-game-office-clean-v1.png") center / 100% 100% no-repeat;
            box-shadow: 0 18px 46px rgba(0, 6, 15, 0.3);
        }

        .wfz-office-search-scene {
            position: absolute;
            z-index: 2;
            inset: 0;
            pointer-events: none;
        }

        .st-key-cash_office_scene
        .stElementContainer:has(.wfz-office-search-scene),
        .st-key-cash_office_scene
        .stHtml:has(.wfz-office-search-scene) {
            position: absolute !important;
            z-index: 2;
            inset: 0 !important;
            width: 100% !important;
            height: 100% !important;
        }

        .wfz-office-search-copy {
            display: none;
        }

        .wfz-office-search-copy span {
            color: #72ddd5;
            font-size: 0.6rem;
            font-weight: 850;
            letter-spacing: 0.13em;
        }

        .wfz-office-search-copy strong {
            display: block;
            margin-top: 0.3rem;
            color: #f2fdff;
            font-size: 1rem;
        }

        .wfz-office-search-copy p {
            margin: 0.3rem 0 0;
            color: #b7ced8 !important;
            font-size: 0.72rem;
            line-height: 1.55;
        }

        .wfz-office-search-count {
            position: absolute;
            right: 1rem;
            bottom: 1rem;
            padding: 0.65rem 0.8rem;
            border: 1px solid rgba(139, 229, 231, 0.2);
            border-radius: 13px;
            color: #a9cbd2;
            background: rgba(3, 16, 29, 0.82);
            backdrop-filter: blur(12px);
            font-size: 0.68rem;
        }

        .wfz-office-search-count strong {
            color: #73e1d5;
            font-size: 1rem;
        }

        .st-key-cash_office_target_0 { --hotspot-x: 41.2%; --hotspot-y: 36%; }
        .st-key-cash_office_target_1 { --hotspot-x: 12.9%; --hotspot-y: 89%; }
        .st-key-cash_office_target_2 { --hotspot-x: 8.8%; --hotspot-y: 63%; }
        .st-key-cash_office_target_3 { --hotspot-x: 40.7%; --hotspot-y: 86%; }
        .st-key-cash_office_target_4 { --hotspot-x: 27.8%; --hotspot-y: 82%; }
        .st-key-cash_office_target_5 { --hotspot-x: 51.9%; --hotspot-y: 83%; }
        .st-key-cash_office_target_6 { --hotspot-x: 71.4%; --hotspot-y: 54%; }
        .st-key-cash_office_target_7 { --hotspot-x: 20.5%; --hotspot-y: 63%; }

        [class*="st-key-cash_office_target_"] {
            position: absolute;
            z-index: 7;
            top: var(--hotspot-y);
            left: var(--hotspot-x);
            width: 2.35rem;
            height: 2.35rem;
            transform: translate(-50%, -50%);
        }

        [class*="st-key-cash_office_target_"] [data-testid="stButton"],
        [class*="st-key-cash_office_target_"] button[data-testid^="stBaseButton"] {
            width: 100%;
            height: 100%;
        }

        [class*="st-key-cash_office_target_"] button[data-testid^="stBaseButton"] {
            min-height: 0 !important;
            width: 100% !important;
            height: 100% !important;
            padding: 0 !important;
            border: 1px solid rgba(117, 238, 231, 0.78) !important;
            border-radius: 50% !important;
            color: #eaffff !important;
            background: radial-gradient(circle, rgba(87, 237, 228, 0.52), rgba(17, 99, 111, 0.22) 52%, transparent 70%) !important;
            box-shadow: 0 0 0 0.3rem rgba(80, 227, 219, 0.08), 0 0 1.25rem rgba(73, 228, 218, 0.48) !important;
            font-size: 0.78rem !important;
            animation: wfz-office-pulse 2.6s ease-in-out infinite;
        }

        [class*="st-key-cash_office_target_"] button[data-testid^="stBaseButton"]:hover {
            border-color: #dffffc !important;
            background: radial-gradient(circle, rgba(102, 245, 233, 0.76), rgba(16, 115, 126, 0.32) 58%, transparent 72%) !important;
            box-shadow: 0 0 0 0.4rem rgba(80, 227, 219, 0.12), 0 0 1.8rem rgba(73, 228, 218, 0.68) !important;
        }

        [class*="st-key-cash_office_target_"] button[data-testid^="stBaseButton"]:disabled {
            border-color: rgba(131, 224, 170, 0.86) !important;
            color: #effff5 !important;
            background: radial-gradient(circle, rgba(102, 222, 154, 0.64), rgba(23, 103, 73, 0.26) 58%, transparent 72%) !important;
            opacity: 1 !important;
            animation: none;
        }

        @keyframes wfz-office-pulse {
            0%, 100% { transform: scale(0.9); opacity: 0.68; }
            50% { transform: scale(1.08); opacity: 1; }
        }

        .wfz-practice-scene,
        .wfz-practice-complete-scene {
            position: absolute;
            z-index: 0;
            inset: 0;
            overflow: hidden;
            background:
                linear-gradient(90deg, rgba(2, 12, 24, 0.42), rgba(3, 15, 27, 0.8)),
                linear-gradient(0deg, rgba(2, 10, 20, 0.78), transparent 54%),
                url("/app/static/cash-game-office-v1.png") center 44% / cover no-repeat;
        }

        .st-key-cash_game_scene_content:has(.wfz-practice-scene),
        .st-key-cash_game_scene_content:has(.wfz-practice-complete-scene) {
            --wfz-practice-terminal-top: 12.75rem;
            --wfz-practice-director-bottom: 12.9rem;
            overflow: hidden;
            padding: 0;
            border: 1px solid rgba(135, 228, 231, 0.17);
            border-radius: 0 0 22px 22px;
            background: #071727;
        }

        /* Practice is a game board, not a document below another title. */
        .st-key-cash_game_shell:has(.wfz-practice-scene)
        .wfz-game-scene-heading,
        .st-key-cash_game_shell:has(.wfz-practice-scene)
        .wfz-game-director-line,
        .st-key-cash_game_shell:has(.wfz-practice-complete-scene)
        .wfz-game-scene-heading,
        .st-key-cash_game_shell:has(.wfz-practice-complete-scene)
        .wfz-game-director-line {
            display: none;
        }

        .st-key-cash_game_shell:has(.wfz-practice-scene)
        .wfz-game-shell-footer,
        .st-key-cash_game_shell:has(.wfz-practice-complete-scene)
        .wfz-game-shell-footer {
            margin-top: 0.24rem;
            padding-top: 0.24rem;
        }

        .st-key-cash_game_scene_content:has(.wfz-practice-scene)
        .stElementContainer:has(.wfz-practice-scene),
        .st-key-cash_game_scene_content:has(.wfz-practice-scene)
        .stHtml:has(.wfz-practice-scene),
        .st-key-cash_game_scene_content:has(.wfz-practice-complete-scene)
        .stElementContainer:has(.wfz-practice-complete-scene),
        .st-key-cash_game_scene_content:has(.wfz-practice-complete-scene)
        .stHtml:has(.wfz-practice-complete-scene) {
            position: absolute !important;
            inset: 0 !important;
            width: 100% !important;
            height: 100% !important;
        }

        .wfz-practice-mission {
            position: absolute;
            top: 1rem;
            left: 1rem;
            width: min(31rem, 48%);
            max-height: 10.75rem;
            overflow-y: auto;
            padding: 0.8rem 0.9rem;
            border: 1px solid rgba(135, 228, 231, 0.24);
            border-left: 3px solid #5addd2;
            border-radius: 4px 15px 15px 4px;
            background: rgba(3, 17, 31, 0.82);
            backdrop-filter: blur(16px);
            box-shadow: 0 18px 46px rgba(0, 7, 16, 0.32);
        }

        .wfz-practice-mission small,
        .wfz-practice-flow small,
        .wfz-practice-director small,
        .wfz-practice-complete-card small {
            color: #69ddd4;
            font-size: 0.56rem;
            font-weight: 850;
            letter-spacing: 0.12em;
        }

        .wfz-practice-mission h2,
        .wfz-practice-complete-card h2 {
            margin: 0.25rem 0 0.3rem;
            color: #f1fdff;
            font-size: clamp(1.2rem, 2.3vw, 1.8rem);
            line-height: 1.08;
        }

        .wfz-practice-mission p,
        .wfz-practice-director p,
        .wfz-practice-complete-card p {
            margin: 0;
            color: #b8cfd8 !important;
            font-size: 0.67rem;
            line-height: 1.5;
        }

        .wfz-practice-facts {
            position: absolute;
            top: 1rem;
            right: 1rem;
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 0.45rem;
            width: min(29rem, 45%);
        }

        .wfz-practice-fact {
            padding: 0.65rem 0.72rem;
            border: 1px solid rgba(139, 229, 231, 0.16);
            border-radius: 13px;
            background: rgba(4, 18, 31, 0.8);
            backdrop-filter: blur(14px);
        }

        .wfz-practice-fact span {
            display: block;
            color: #789aaa;
            font-size: 0.55rem;
            font-weight: 760;
        }

        .wfz-practice-fact strong {
            display: block;
            margin-top: 0.12rem;
            color: #effdff;
            font-size: 0.98rem;
        }

        .wfz-practice-flow {
            position: absolute;
            top: 14.6rem;
            right: 1rem;
            bottom: 1rem;
            box-sizing: border-box;
            width: min(29rem, 45%);
            padding: 0.75rem;
            border: 1px solid rgba(139, 229, 231, 0.17);
            border-radius: 15px;
            background: rgba(3, 16, 29, 0.83);
            backdrop-filter: blur(15px);
            overflow-y: auto;
        }

        .wfz-practice-flow-row {
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 0.32rem;
            margin-top: 0.5rem;
        }

        .wfz-practice-flow-node {
            position: relative;
            min-width: 0;
            padding: 0.55rem 0.35rem;
            border: 1px solid rgba(112, 216, 215, 0.18);
            border-radius: 11px;
            background: rgba(255, 255, 255, 0.035);
            text-align: center;
        }

        .wfz-practice-flow-node b {
            display: block;
            color: #75e2da;
            font-size: 0.58rem;
        }

        .wfz-practice-flow-node span {
            display: block;
            overflow: hidden;
            margin-top: 0.16rem;
            color: #c6dde4;
            font-size: 0.54rem;
            text-overflow: ellipsis;
            white-space: nowrap;
        }

        .wfz-practice-flow-node em {
            display: -webkit-box;
            overflow: hidden;
            margin-top: 0.2rem;
            color: #789aaa;
            font-size: 0.48rem;
            font-style: normal;
            line-height: 1.35;
            -webkit-box-orient: vertical;
            -webkit-line-clamp: 2;
        }

        .wfz-practice-flow-node--profit {
            border-color: rgba(111, 169, 255, 0.38);
            background: rgba(47, 96, 168, 0.12);
        }

        .wfz-practice-flow-node--cash {
            border-color: rgba(100, 224, 190, 0.38);
            background: rgba(35, 135, 111, 0.12);
        }

        .wfz-practice-flow-node--neutral {
            opacity: 0.72;
        }

        .wfz-practice-director {
            position: absolute;
            top: 9.75rem;
            right: 1rem;
            bottom: auto;
            width: min(29rem, 45%);
            max-height: 4.15rem;
            overflow-y: auto;
            padding: 0.65rem 0.75rem;
            border-left: 3px solid #e3b36c;
            border-radius: 4px 13px 13px 4px;
            background: rgba(8, 20, 31, 0.84);
            backdrop-filter: blur(14px);
        }

        .wfz-practice-director--retry {
            border-left-color: #ff917d;
        }

        .st-key-cash_game_scene_content:has(.wfz-practice-scene)
        [data-testid="stForm"] {
            position: absolute;
            z-index: 6;
            top: var(--wfz-practice-terminal-top);
            bottom: 1rem;
            left: 1rem;
            box-sizing: border-box;
            width: min(31rem, 48%);
            height: auto !important;
            min-height: 0 !important;
            margin: 0;
            overflow: auto;
            padding: 0.82rem 0.9rem 0.9rem;
            border-color: rgba(150, 237, 234, 0.25) !important;
            background: rgba(3, 17, 30, 0.9) !important;
            backdrop-filter: blur(18px);
            box-shadow: 0 22px 56px rgba(0, 6, 15, 0.46) !important;
            scrollbar-width: thin;
        }

        .st-key-cash_game_scene_content:has(.wfz-practice-scene)
        .st-key-cash_timing_order_terminal {
            position: absolute;
            z-index: 6;
            /* Keep a dedicated band below the variable-height mission copy.
               Long copy scrolls inside the mission card instead of being
               covered by this terminal at larger font/zoom settings. */
            top: var(--wfz-practice-terminal-top);
            bottom: 1rem;
            left: 1rem;
            box-sizing: border-box;
            width: min(31rem, 48%);
            min-height: 0;
            overflow: auto;
            padding: 0.65rem 0.78rem 0.72rem;
            border: 1px solid rgba(150, 237, 234, 0.25);
            border-radius: 18px;
            background: rgba(3, 17, 30, 0.9);
            backdrop-filter: blur(18px);
            box-shadow: 0 22px 56px rgba(0, 6, 15, 0.46);
            scrollbar-width: thin;
        }

        .st-key-cash_timing_order_terminal button,
        .st-key-cash_timing_order_terminal [data-testid^="stBaseButton"] {
            min-height: 2.6rem;
            padding: 0.38rem 0.5rem;
            border-color: rgba(134, 199, 203, 0.58) !important;
            background: linear-gradient(
                135deg,
                rgba(250, 253, 252, 0.98),
                rgba(218, 234, 235, 0.98)
            ) !important;
            color: #0a2939 !important;
            box-shadow: 0 7px 16px rgba(0, 8, 18, 0.18) !important;
        }

        .st-key-cash_timing_order_terminal button p,
        .st-key-cash_timing_order_terminal button span,
        .st-key-cash_timing_order_terminal [data-testid^="stBaseButton"] p,
        .st-key-cash_timing_order_terminal [data-testid^="stBaseButton"] span {
            color: #0a2939 !important;
            font-weight: 780 !important;
        }

        .st-key-cash_timing_order_terminal button:hover,
        .st-key-cash_timing_order_terminal [data-testid^="stBaseButton"]:hover {
            border-color: rgba(102, 230, 220, 0.72) !important;
            background: linear-gradient(
                135deg,
                rgba(225, 254, 250, 0.99),
                rgba(183, 228, 228, 0.99)
            ) !important;
            transform: translateY(-1px);
        }

        .st-key-cash_game_scene_content:has(.wfz-practice-scene)
        [role="radiogroup"] {
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 0.42rem;
        }

        .st-key-cash_game_scene_content:has(.wfz-practice-scene)
        [role="radiogroup"] > label {
            box-sizing: border-box;
            min-width: 0;
            margin: 0;
            padding: 0.48rem 0.52rem;
            border: 1px solid rgba(128, 220, 222, 0.15);
            border-radius: 11px;
            background: rgba(255, 255, 255, 0.035);
        }

        .st-key-cash_game_scene_content:has(.wfz-practice-scene)
        [role="radiogroup"] > label:hover {
            border-color: rgba(113, 227, 218, 0.42);
            background: rgba(32, 126, 137, 0.18);
        }

        .wfz-practice-complete-card {
            position: absolute;
            top: 50%;
            left: 50%;
            width: min(42rem, calc(100% - 2rem));
            max-height: calc(100% - 6.3rem);
            overflow-y: auto;
            padding: 1.3rem 1.4rem;
            border: 1px solid rgba(139, 229, 231, 0.25);
            border-radius: 20px;
            background: rgba(3, 17, 30, 0.88);
            backdrop-filter: blur(20px);
            box-shadow: 0 28px 70px rgba(0, 6, 15, 0.48);
            transform: translate(-50%, -55%);
        }

        .wfz-practice-complete-result {
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 0.65rem;
            margin-top: 0.85rem;
        }

        .wfz-practice-complete-result div {
            padding: 0.75rem;
            border: 1px solid rgba(135, 227, 228, 0.15);
            border-radius: 13px;
            background: rgba(255, 255, 255, 0.035);
        }

        .wfz-practice-complete-result span {
            display: block;
            color: #789aaa;
            font-size: 0.58rem;
        }

        .wfz-practice-complete-result strong {
            display: block;
            margin-top: 0.25rem;
            color: #edfdff;
            font-size: 0.86rem;
        }

        .st-key-cash_game_scene_content:has(.wfz-practice-complete-scene)
        .stButton {
            position: fixed !important;
            z-index: 10000;
            right: auto;
            left: 50%;
            bottom: clamp(1rem, 2.5vh, 1.8rem);
            width: min(31rem, calc(100% - 2rem));
            transform: translateX(-50%);
        }

        .st-key-cash_game_scene_content:has(.wfz-intake-scene)
        [data-testid="stForm"] {
            position: absolute;
            z-index: 6;
            left: 3.25%;
            bottom: 2rem;
            box-sizing: border-box;
            width: min(31rem, 43%);
            height: auto !important;
            min-height: 0 !important;
            margin: 0;
            padding: 1rem 1.05rem 1.05rem;
            border-color: rgba(150, 237, 234, 0.28) !important;
            background: rgba(3, 17, 30, 0.88) !important;
            backdrop-filter: blur(18px);
            box-shadow: 0 22px 56px rgba(0, 6, 15, 0.46) !important;
        }

        .st-key-cash_game_scene_content:has(.wfz-intake-scene)
        [data-testid="stForm"]::before {
            content: "01 · 建立调查身份 / IDENTITY INTAKE";
        }

        .wfz-game-prologue,
        .wfz-game-scene-card,
        .st-key-cash_game_shell [data-testid="stVerticalBlockBorderWrapper"],
        .st-key-cash_game_shell [data-testid="stForm"] {
            border: 1px solid rgba(132, 224, 226, 0.15) !important;
            border-radius: 18px !important;
            background:
                linear-gradient(145deg, rgba(18, 48, 70, 0.82), rgba(11, 33, 51, 0.88)) !important;
            box-shadow: 0 18px 38px rgba(0, 8, 19, 0.18) !important;
        }

        .wfz-game-prologue {
            margin: 0.2rem 0 1rem;
            padding: 1.55rem 1.7rem;
        }

        .st-key-cash_game_shell [data-testid="stForm"] {
            position: relative;
            overflow: hidden;
            padding: 1.15rem 1.2rem 1.25rem;
        }

        .st-key-cash_game_shell [data-testid="stForm"]::before {
            content: "IDENTITY TERMINAL · SECURE CHANNEL";
            display: block;
            margin-bottom: 0.8rem;
            color: #66d8d0;
            font-size: 0.62rem;
            font-weight: 850;
            letter-spacing: 0.13em;
        }

        .wfz-game-prologue-kicker,
        .wfz-game-card-kicker {
            color: #6edbd2;
            font-size: 0.65rem;
            font-weight: 850;
            letter-spacing: 0.13em;
        }

        .wfz-game-prologue h2,
        .wfz-game-scene-card h3 {
            margin: 0.65rem 0 0.7rem;
            color: #f0fcff !important;
        }

        .wfz-game-prologue p,
        .wfz-game-scene-card p,
        .st-key-cash_game_shell p,
        .st-key-cash_game_shell label,
        .st-key-cash_game_shell [data-testid="stCaptionContainer"] {
            color: #b1c7d2 !important;
        }

        .wfz-game-rules {
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 0.75rem;
            margin-top: 1.1rem;
        }

        .wfz-game-rule {
            padding: 0.85rem 0.9rem;
            border: 1px solid rgba(126, 218, 220, 0.11);
            border-radius: 13px;
            background: rgba(255, 255, 255, 0.032);
        }

        .wfz-game-rule strong {
            display: block;
            margin-bottom: 0.3rem;
            color: #dff7f8;
            font-size: 0.75rem;
        }

        .wfz-game-rule span {
            color: #8fa9b8;
            font-size: 0.69rem;
            line-height: 1.55;
        }

        .st-key-cash_game_shell h1,
        .st-key-cash_game_shell h2,
        .st-key-cash_game_shell h3,
        .st-key-cash_game_shell h4 {
            color: #edfaff !important;
        }

        .st-key-cash_game_shell [data-testid="stAlert"] {
            border: 1px solid rgba(132, 224, 226, 0.13) !important;
            background: rgba(24, 65, 84, 0.72) !important;
        }

        .st-key-cash_game_shell [data-testid="stExpander"] {
            border: 1px solid rgba(132, 224, 226, 0.13) !important;
            background: rgba(12, 35, 53, 0.86) !important;
        }

        .st-key-cash_game_shell [data-testid="stExpander"] summary,
        .st-key-cash_game_shell [data-testid="stExpander"] svg,
        .st-key-cash_game_shell [data-testid="stExpander"] p {
            color: #c8e0e6 !important;
        }

        .st-key-cash_game_shell [data-testid="stTextInputRootElement"],
        .st-key-cash_game_shell [data-testid="stTextAreaRootElement"],
        .st-key-cash_game_shell [data-baseweb="select"] > div {
            border-color: rgba(132, 224, 226, 0.18) !important;
            background: rgba(3, 20, 34, 0.72) !important;
        }

        .st-key-cash_game_shell input,
        .st-key-cash_game_shell textarea,
        .st-key-cash_game_shell [role="option"],
        .st-key-cash_game_shell [role="radiogroup"] p,
        .st-key-cash_game_shell [data-baseweb="select"] span {
            color: #e9f8fb !important;
            -webkit-text-fill-color: #e9f8fb !important;
        }

        .st-key-cash_game_shell .stButton > button,
        .st-key-cash_game_shell .stFormSubmitButton > button,
        .st-key-cash_game_shell .stDownloadButton > button {
            min-height: 3.1rem;
            border: 1px solid rgba(157, 240, 235, 0.22) !important;
            background: linear-gradient(105deg, #155985, #119c9a) !important;
            box-shadow: 0 13px 28px rgba(0, 18, 31, 0.32) !important;
        }

        .st-key-cash_game_shell:has(.st-key-cash_game_controls)
        .wfz-game-commandbar {
            padding-right: 22.8rem;
        }

        .st-key-cash_game_shell:has(.st-key-cash_game_controls)
        .wfz-game-save-state,
        .st-key-cash_game_shell:has(.st-key-cash_game_controls)
        .wfz-game-exit {
            display: none;
        }

        .st-key-cash_game_controls {
            position: absolute;
            z-index: 90;
            top: 1.58rem;
            right: 1.8rem;
            width: 21.2rem;
        }

        .st-key-cash_game_controls [data-testid="stHorizontalBlock"] {
            gap: 0.35rem;
        }

        .st-key-cash_game_controls .stButton > button,
        .st-key-cash_game_controls button[data-testid^="stBaseButton"] {
            min-height: 2.25rem !important;
            padding: 0.3rem 0.48rem !important;
            border-color: rgba(140, 225, 226, 0.2) !important;
            border-radius: 999px !important;
            background: rgba(7, 30, 48, 0.94) !important;
            box-shadow: none !important;
            font-size: 0.65rem !important;
            white-space: nowrap;
        }

        .st-key-cash_game_controls .stButton > button:hover,
        .st-key-cash_game_controls button[data-testid^="stBaseButton"]:hover {
            border-color: rgba(96, 226, 219, 0.58) !important;
            background: rgba(20, 92, 103, 0.94) !important;
        }

        .st-key-cash_game_scene_content:has(.wfz-game-control-scene) {
            overflow: hidden;
            padding: 0;
            border: 1px solid rgba(135, 228, 231, 0.17);
            border-radius: 0 0 22px 22px;
            background: #071727;
        }

        .st-key-cash_game_control_overlay {
            position: absolute;
            z-index: 8;
            inset: 0;
            box-sizing: border-box;
            overflow: auto;
            padding: clamp(1rem, 4vw, 3.2rem) clamp(1rem, 7vw, 7rem);
            background:
                linear-gradient(90deg, rgba(2, 12, 24, 0.84), rgba(3, 18, 31, 0.7)),
                url("/app/static/cash-game-office-v1.png") center 42% / cover no-repeat;
            scrollbar-width: thin;
        }

        .wfz-game-control-scene {
            max-width: 46rem;
            margin: 0 auto 0.85rem;
            padding: 1rem 1.1rem;
            border: 1px solid rgba(128, 224, 224, 0.25);
            border-left: 4px solid #5ddbd1;
            border-radius: 5px 18px 18px 5px;
            background: rgba(3, 17, 30, 0.9);
            box-shadow: 0 22px 52px rgba(0, 6, 16, 0.4);
            backdrop-filter: blur(18px);
        }

        .wfz-game-control-scene--reset {
            border-left-color: #e9b56b;
        }

        .wfz-game-control-scene small {
            color: #6fddd4;
            font-size: 0.6rem;
            font-weight: 850;
            letter-spacing: 0.12em;
        }

        .wfz-game-control-scene h2 {
            margin: 0.3rem 0;
            color: #f2fdff;
            font-size: clamp(1.35rem, 3vw, 2.1rem);
        }

        .wfz-game-control-scene p {
            margin: 0;
            color: #bfd4db !important;
            line-height: 1.6;
        }

        .st-key-cash_game_control_overlay [data-testid="stForm"],
        .st-key-cash_game_control_overlay [data-testid="stAlert"],
        .st-key-cash_game_control_overlay > div {
            max-width: 46rem;
            margin-right: auto;
            margin-left: auto;
        }

        .wfz-keepsake-reward {
            position: relative;
            display: grid;
            grid-template-columns: minmax(190px, 0.68fr) minmax(0, 1.32fr);
            min-height: 100%;
            overflow: hidden;
            border: 1px solid rgba(146, 224, 227, 0.2);
            border-radius: 22px;
            background:
                radial-gradient(circle at 78% 18%, rgba(89, 221, 215, 0.13), transparent 28%),
                linear-gradient(135deg, #061526, #0b2940 68%, #102b3b);
            box-shadow: 0 24px 54px rgba(0, 7, 18, 0.38);
        }

        .wfz-keepsake-reward-portrait {
            min-height: 280px;
            background-image:
                linear-gradient(90deg, transparent 62%, rgba(6,21,38,0.96)),
                url("/app/static/cash-game-character-roster-v1.png");
            background-repeat: no-repeat;
            background-position:
                center,
                calc(var(--mentor-col) * 50%) calc(var(--mentor-row) * 50%);
            background-size: 100% 100%, 300% 300%;
        }

        .wfz-keepsake-reward-copy {
            position: relative;
            z-index: 2;
            align-self: center;
            padding: clamp(1.1rem, 3.5vw, 2.8rem);
        }

        .wfz-keepsake-reward-copy small {
            color: #72ddd3;
            font-size: 0.62rem;
            font-weight: 850;
            letter-spacing: 0.13em;
        }

        .wfz-keepsake-reward-copy h2 {
            max-width: 680px;
            margin: 0.5rem 0 0.7rem;
            color: #f4fdff;
            font-size: clamp(1.45rem, 3.2vw, 2.5rem);
            line-height: 1.12;
        }

        .wfz-keepsake-reward-copy p,
        .wfz-keepsake-reward-copy blockquote {
            color: #bed5dd;
            line-height: 1.7;
        }

        .wfz-keepsake-reward-copy blockquote {
            margin: 0.9rem 0;
            padding-left: 0.8rem;
            border-left: 3px solid #65dbd2;
            font-weight: 720;
        }

        .wfz-keepsake-reward-copy > span {
            color: #6f8c9d;
            font-size: 0.62rem;
        }

        .wfz-keepsake-reward-mark {
            position: absolute;
            top: 0.7rem;
            right: 1rem;
            color: rgba(125, 232, 223, 0.19);
            font-size: clamp(4rem, 9vw, 8rem);
            line-height: 1;
        }

        .st-key-cash_game_scene_content:has(.wfz-keepsake-reward)
        .stButton > button {
            position: absolute;
            z-index: 6;
            right: 2rem;
            bottom: 1.25rem;
            width: min(20rem, calc(100% - 4rem));
        }

        .st-key-cash_game_scene_content:has(.wfz-intake-scene) {
            position: relative;
        }

        .st-key-cash_game_scene_content {
            position: relative;
        }

        .st-key-cash_hidden_keepsake_one {
            position: absolute;
            z-index: 8;
            top: 58%;
            left: 44%;
            width: 2.2rem;
            transform: rotate(-8deg);
        }

        .st-key-cash_hidden_keepsake_one [data-testid="stBaseButton-secondary"] {
            width: 1.35rem !important;
            min-height: 1.35rem !important;
            padding: 0 !important;
            border: 0 !important;
            border-radius: 50%;
            color: rgba(185, 240, 244, 0.42);
            background: radial-gradient(circle, rgba(120, 234, 229, 0.2), transparent 68%) !important;
            box-shadow: none !important;
            font-size: 0.65rem;
            opacity: 0.22;
            animation: wfz-keepsake-glint 4.8s ease-in-out infinite;
        }

        .st-key-cash_hidden_keepsake_one [data-testid="stBaseButton-secondary"]:hover {
            color: #d5ffff;
            background: radial-gradient(circle, rgba(120, 234, 229, 0.45), transparent 70%);
            box-shadow: 0 0 20px rgba(87, 226, 219, 0.26);
        }

        div[class*="st-key-cash_hidden_keepsake_"]:not(.st-key-cash_hidden_keepsake_one) {
            position: absolute;
            z-index: 9;
            top: 23%;
            left: 83%;
            width: 2rem;
        }

        div[class*="st-key-cash_hidden_keepsake_"]:not(.st-key-cash_hidden_keepsake_one)
        [data-testid="stBaseButton-secondary"] {
            width: 1.15rem !important;
            min-height: 1.15rem !important;
            padding: 0 !important;
            border: 0 !important;
            border-radius: 50%;
            color: rgba(176, 235, 239, 0.28);
            background: radial-gradient(circle, rgba(98, 225, 218, 0.14), transparent 69%) !important;
            box-shadow: none !important;
            font-size: 0.7rem;
            opacity: 0.16;
            animation: wfz-keepsake-glint 5.6s ease-in-out infinite;
        }

        .st-key-cash_game_shell:has([data-mentor-step="3"])
        div[class*="st-key-cash_hidden_keepsake_"] { top: 71%; left: 63%; }
        .st-key-cash_game_shell:has([data-mentor-step="4"])
        div[class*="st-key-cash_hidden_keepsake_"] { top: 58%; left: 17%; }
        .st-key-cash_game_shell:has([data-mentor-step="5"])
        div[class*="st-key-cash_hidden_keepsake_"] { top: 77%; left: 88%; }
        .st-key-cash_game_shell:has([data-mentor-step="6"])
        div[class*="st-key-cash_hidden_keepsake_"] { top: 36%; left: 47%; }
        .st-key-cash_game_shell:has([data-mentor-step="7"])
        div[class*="st-key-cash_hidden_keepsake_"] { top: 82%; left: 25%; }
        .st-key-cash_game_shell:has([data-mentor-step="8"])
        div[class*="st-key-cash_hidden_keepsake_"] { top: 64%; left: 76%; }

        @keyframes wfz-keepsake-glint {
            0%, 72%, 100% { opacity: 0.18; transform: scale(0.82); }
            78% { opacity: 0.82; transform: scale(1.08); }
            84% { opacity: 0.3; transform: scale(0.9); }
        }

        .wfz-mentor-council-intro {
            display: grid;
            grid-template-columns: minmax(0, 1fr) auto;
            gap: 1rem;
            align-items: end;
            padding: 0.8rem 0.9rem;
            border: 1px solid rgba(119, 219, 215, 0.18);
            border-radius: 16px;
            background:
                linear-gradient(135deg, rgba(7, 28, 45, 0.96), rgba(11, 48, 65, 0.88)),
                repeating-linear-gradient(90deg, transparent 0 79px, rgba(255,255,255,0.018) 80px);
        }

        .wfz-mentor-council-intro small,
        .wfz-mentor-council-intro span {
            color: #71dcd5;
            font-size: 0.58rem;
            font-weight: 820;
            letter-spacing: 0.11em;
        }

        .wfz-mentor-council-intro h2 {
            margin: 0.25rem 0;
            color: #f1fcff;
            font-size: clamp(1.4rem, 3vw, 2.25rem);
        }

        .wfz-mentor-council-intro p {
            max-width: 760px;
            margin: 0;
            color: #a9c4ce !important;
            line-height: 1.55;
        }

        .wfz-council-mentor {
            position: relative;
            min-height: 138px;
            overflow: hidden;
            border: 1px solid rgba(121, 205, 207, 0.14);
            border-radius: 14px;
            background: linear-gradient(145deg, rgba(11, 40, 57, 0.96), rgba(5, 21, 35, 0.96));
        }

        .wfz-council-mentor-portrait {
            position: absolute;
            inset: 0 52% 0 0;
            background-image:
                linear-gradient(90deg, transparent 36%, rgba(7,25,39,0.96)),
                url("/app/static/cash-game-character-roster-v1.png");
            background-repeat: no-repeat;
            background-position:
                center,
                calc(var(--mentor-col) * 50%) calc(var(--mentor-row) * 50%);
            background-size: 100% 100%, 300% 300%;
        }

        .wfz-council-mentor-copy {
            position: relative;
            z-index: 2;
            margin-left: 43%;
            padding: 0.7rem 0.55rem 0.55rem;
        }

        .wfz-council-mentor-copy small,
        .wfz-council-mentor-copy strong,
        .wfz-council-mentor-copy span {
            display: block;
        }

        .wfz-council-mentor-copy small {
            color: #6cd8d2;
            font-size: 0.48rem;
            letter-spacing: 0.08em;
        }

        .wfz-council-mentor-copy strong {
            margin: 0.14rem 0;
            color: #f3fbfd;
            font-size: 0.83rem;
        }

        .wfz-council-mentor-copy span {
            color: #8daab7;
            font-size: 0.55rem;
            line-height: 1.35;
        }

        .wfz-council-hint {
            margin: 0.35rem 0;
            padding: 0.65rem 0.78rem;
            border-left: 3px solid #68d9d1;
            border-radius: 4px 12px 12px 4px;
            background: rgba(26, 93, 104, 0.14);
        }

        .wfz-council-hint strong {
            color: #dff9f7;
            font-size: 0.72rem;
        }

        .wfz-council-hint p {
            margin: 0.18rem 0 0;
            color: #9fbcc6 !important;
            font-size: 0.68rem;
            line-height: 1.5;
        }

        .wfz-game-shell-footer {
            margin-top: 1.15rem;
            padding-top: 1rem;
            border-top: 1px solid rgba(132, 224, 226, 0.09);
            color: #688497;
            font-size: 0.65rem;
            line-height: 1.6;
            text-align: center;
        }

        @media (max-width: 760px) {
            .st-key-cash_game_shell {
                flex-basis: calc(100dvh - 0.8rem);
                height: calc(100dvh - 0.8rem);
                padding: 0.4rem 0.4rem 0.75rem;
                border-radius: 21px;
            }

            .wfz-game-commandbar {
                align-items: flex-start;
                padding: 0.6rem 0.7rem;
            }

            .st-key-cash_game_shell:has(.st-key-cash_game_controls)
            .wfz-game-commandbar {
                padding-right: 0.7rem;
                padding-bottom: 3.35rem;
            }

            .st-key-cash_game_controls {
                top: 3.82rem;
                right: 0.75rem;
                left: 0.75rem;
                width: auto;
            }

            .st-key-cash_game_controls [data-testid="stHorizontalBlock"] {
                flex-direction: row !important;
                flex-wrap: nowrap !important;
                gap: 0.28rem !important;
            }

            .st-key-cash_game_controls [data-testid="stColumn"] {
                flex: 1 1 0 !important;
                width: auto !important;
                min-width: 0 !important;
            }

            .st-key-cash_game_controls .stButton > button,
            .st-key-cash_game_controls button[data-testid^="stBaseButton"] {
                min-height: 2rem !important;
                padding: 0.24rem 0.2rem !important;
                font-size: 0.58rem !important;
            }

            .st-key-cash_game_control_overlay {
                padding: 0.7rem;
            }

            .wfz-game-control-scene {
                padding: 0.75rem 0.8rem;
            }

            .wfz-keepsake-reward {
                grid-template-columns: 1fr;
            }

            .wfz-keepsake-reward-portrait {
                min-height: 10rem;
                background-image:
                    linear-gradient(0deg, rgba(6,21,38,0.98), transparent 56%),
                    url("/app/static/cash-game-character-roster-v1.png");
                background-position:
                    center,
                    calc(var(--mentor-col) * 50%) calc(var(--mentor-row) * 50%);
                background-size: 100% 100%, 300% 300%;
            }

            .wfz-keepsake-reward-copy {
                padding: 0.8rem 0.9rem 4.4rem;
            }

            .st-key-cash_game_scene_content:has(.wfz-keepsake-reward)
            .stButton > button {
                right: 1rem;
                bottom: 0.85rem;
                width: calc(100% - 2rem);
            }

            .st-key-cash_hidden_keepsake_one {
                top: 46%;
                left: 69%;
            }

            .wfz-mentor-council-intro {
                grid-template-columns: 1fr;
            }

            .wfz-council-mentor {
                min-height: 112px;
            }

            .st-key-cash_game_scene_content {
                min-height: 10rem;
            }

            .st-key-cash_game_shell:has(.wfz-game-screen--intake)
            .st-key-cash_game_scene_content {
                min-height: 0;
            }

            .wfz-game-screen--intake .wfz-game-commandbar {
                flex-direction: row;
                align-items: center;
            }

            .wfz-game-screen--intake .wfz-game-save-state {
                display: none;
            }

            .wfz-intake-scene {
                background-position: 63% 45%;
            }

            .wfz-intake-mission {
                top: 0.7rem;
                left: 0.7rem;
                width: calc(100% - 1.4rem);
                padding: 0.65rem 0.75rem;
            }

            .wfz-intake-mission p,
            .wfz-intake-objectives,
            .wfz-intake-dialogue {
                display: none;
            }

            .wfz-office-search-scene {
                min-height: 13rem;
                background-position: 62% 44%;
            }

            .wfz-office-search-copy {
                top: 0.7rem;
                left: 0.7rem;
                width: calc(100% - 1.4rem);
                padding: 0.75rem 0.8rem;
            }

            .wfz-office-search-count {
                right: 0.7rem;
                bottom: 0.7rem;
            }

            .st-key-cash_game_scene_content:has(.wfz-intake-scene)
            [data-testid="stForm"] {
                right: 0.7rem;
                bottom: 0.7rem;
                left: 0.7rem;
                width: auto;
                padding: 0.8rem 0.85rem 0.9rem;
            }

            .wfz-practice-scene,
            .wfz-practice-complete-scene {
                background-position: 61% 44%;
            }

            .wfz-practice-mission {
                top: 0.55rem;
                left: 0.55rem;
                width: calc(100% - 1.1rem);
                padding: 0.58rem 0.65rem;
            }

            .wfz-practice-mission p {
                display: none;
            }

            .wfz-practice-facts {
                top: 5.1rem;
                right: 0.55rem;
                left: 0.55rem;
                grid-template-columns: repeat(4, minmax(0, 1fr));
                gap: 0.25rem;
                width: auto;
            }

            .wfz-practice-fact {
                padding: 0.42rem 0.32rem;
                text-align: center;
            }

            .wfz-practice-fact span {
                font-size: 0.48rem;
            }

            .wfz-practice-fact strong {
                font-size: 0.67rem;
            }

            .wfz-practice-flow,
            .wfz-practice-director {
                display: none;
            }

            .st-key-cash_game_scene_content:has(.wfz-practice-scene)
            [data-testid="stForm"],
            .st-key-cash_game_scene_content:has(.wfz-practice-scene)
            .st-key-cash_timing_order_terminal {
                top: 8.55rem;
                right: 0.55rem;
                bottom: 0.55rem;
                left: 0.55rem;
                width: auto;
                padding: 0.65rem 0.7rem 0.72rem;
            }

            .st-key-cash_game_scene_content:has(.wfz-practice-scene)
            [role="radiogroup"] {
                grid-template-columns: 1fr;
            }

            .wfz-practice-complete-card {
                width: calc(100% - 1.1rem);
                padding: 1rem;
            }

            .wfz-practice-complete-result {
                grid-template-columns: 1fr;
            }

            .wfz-game-commandbar,
            .wfz-game-scene-heading,
            .wfz-game-director-line {
                grid-template-columns: 1fr;
                flex-direction: row;
            }

            .wfz-game-hud {
                display: flex;
                width: auto;
                justify-content: flex-end;
            }

            .wfz-game-hud-item,
            .wfz-game-save-state {
                display: none;
            }

            .wfz-learning-loop {
                grid-template-columns: repeat(9, minmax(82px, 1fr));
                padding: 0.38rem 0.45rem;
            }

            .wfz-keepsake-inventory {
                grid-template-columns: auto auto;
                padding: 0.26rem 0.45rem 0.35rem;
            }

            .wfz-keepsake-slots {
                grid-column: 1 / -1;
                grid-template-columns: repeat(9, 60px);
                overflow-x: auto;
                padding-bottom: 0.1rem;
                scrollbar-width: thin;
            }

            .wfz-game-scene-heading {
                grid-template-columns: auto minmax(0, 1fr);
                gap: 0.5rem;
                padding: 0.42rem 0.55rem 0.3rem;
            }

            .wfz-game-screen[data-mentor-step="2"] .wfz-game-scene-heading,
            .wfz-game-screen[data-mentor-step="5"] .wfz-game-scene-heading,
            .wfz-game-screen[data-mentor-step="8"] .wfz-game-scene-heading {
                grid-template-columns: auto minmax(0, 1fr);
            }

            .wfz-game-screen[data-mentor-step="2"] .wfz-scene-mentor,
            .wfz-game-screen[data-mentor-step="5"] .wfz-scene-mentor,
            .wfz-game-screen[data-mentor-step="8"] .wfz-scene-mentor {
                order: initial;
            }

            .wfz-scene-mentor {
                grid-column: 1 / -1;
                grid-template-columns: 96px minmax(0, 1fr);
                padding: 0.22rem 0.34rem;
            }

            .wfz-scene-mentor-portrait {
                width: 96px;
                height: 54px;
            }

            .wfz-game-screen[data-mentor-step="3"] .wfz-scene-mentor,
            .wfz-game-screen[data-mentor-step="6"] .wfz-scene-mentor,
            .wfz-game-screen[data-mentor-step="9"] .wfz-scene-mentor {
                grid-template-columns: 96px minmax(0, 1fr);
            }

            .wfz-game-screen[data-mentor-step="3"] .wfz-scene-mentor-portrait,
            .wfz-game-screen[data-mentor-step="6"] .wfz-scene-mentor-portrait,
            .wfz-game-screen[data-mentor-step="9"] .wfz-scene-mentor-portrait {
                width: 96px;
            }

            .wfz-game-screen--intake > .wfz-scene-mentor {
                width: calc(100% - 1.1rem);
                margin: 0.35rem 0.55rem 0.45rem;
            }

            .wfz-game-director-line {
                grid-template-columns: auto minmax(0, 1fr);
                gap: 0.35rem;
                margin: 0 0.55rem 0.42rem;
            }

            .wfz-game-rules {
                grid-template-columns: 1fr;
            }

            .wfz-game-prologue {
                padding: 1.15rem 1.05rem;
            }
        }

        /* Visual-first scene layer -------------------------------------------------
           Each case scene is now staged like a fixed investigation game screen.
           The mentor photograph is part of the scene, not a tiny decorative avatar;
           Streamlit inputs remain real controls, but sit on a compact case terminal. */
        .st-key-cash_game_shell:has(.wfz-visual-stage)
        .wfz-game-scene-heading,
        .st-key-cash_game_shell:has(.wfz-visual-stage)
        .wfz-game-director-line,
        .st-key-cash_game_shell:has(.wfz-visual-stage)
        .wfz-keepsake-inventory,
        .st-key-cash_game_shell:has(.wfz-visual-stage)
        .wfz-learning-loop {
            display: none !important;
        }

        .st-key-cash_game_scene_content:has(.wfz-visual-stage) {
            isolation: isolate;
            overflow-y: auto;
            padding: clamp(10rem, 26vh, 15rem) calc(36% + 1rem) 4.6rem 1rem !important;
            border: 1px solid rgba(143, 227, 229, 0.14);
            border-radius: 22px;
            background: #071726;
        }

        .st-key-cash_game_scene_content:has(.wfz-visual-stage)::after {
            display: none;
        }

        .wfz-visual-stage {
            position: absolute;
            z-index: 0;
            inset: 0;
            min-height: 100%;
            overflow: hidden;
            pointer-events: none;
            background:
                radial-gradient(circle at 75% 22%, rgba(91, 213, 218, 0.12), transparent 28rem),
                linear-gradient(135deg, #071521, #0a2635);
        }

        .st-key-cash_game_scene_content:has(.wfz-visual-stage)
        .stElementContainer:has(.wfz-visual-stage),
        .st-key-cash_game_scene_content:has(.wfz-visual-stage)
        .stHtml:has(.wfz-visual-stage) {
            position: static !important;
            width: 0 !important;
            height: 0 !important;
            min-height: 0 !important;
            margin: 0 !important;
            padding: 0 !important;
        }

        .wfz-visual-stage > img {
            position: absolute;
            inset: 0 0 0 auto;
            width: 48%;
            height: 100%;
            object-fit: cover;
            object-position: center;
            filter: saturate(0.94) contrast(1.04) brightness(0.88);
        }

        .wfz-visual-stage::before {
            content: "";
            position: absolute;
            z-index: 2;
            inset: 0;
            background:
                linear-gradient(90deg, #071726 0 47%, rgba(7, 23, 38, 0.88) 59%, transparent 82%),
                linear-gradient(0deg, rgba(5, 16, 27, 0.76), transparent 38%),
                repeating-linear-gradient(0deg, rgba(125, 226, 226, 0.022) 0 1px, transparent 1px 4px);
        }

        .wfz-visual-stage-copy {
            position: absolute;
            z-index: 3;
            top: clamp(1rem, 3vh, 2.2rem);
            left: 1.1rem;
            width: min(57%, 660px);
            padding-left: 0.9rem;
            border-left: 3px solid var(--mentor-accent, #62ddd4);
        }

        .wfz-visual-stage-copy small,
        .wfz-visual-stage-mentor small {
            display: block;
            color: var(--mentor-accent, #78e2da);
            font-size: 0.58rem;
            font-weight: 850;
            letter-spacing: 0.13em;
        }

        .wfz-visual-stage-copy strong {
            display: block;
            margin: 0.38rem 0 0.5rem;
            color: #f5fdff;
            font-size: clamp(1.45rem, 3vw, 2.75rem);
            line-height: 1.04;
            letter-spacing: -0.045em;
            text-shadow: 0 12px 32px rgba(0, 8, 18, 0.55);
        }

        .wfz-visual-stage-copy p {
            max-width: 540px;
            margin: 0;
            color: #a9c5d0 !important;
            font-size: clamp(0.72rem, 1.25vw, 0.92rem);
            line-height: 1.55;
        }

        .wfz-visual-stage-mentor {
            position: absolute;
            z-index: 4;
            right: 1.1rem;
            bottom: 1rem;
            width: min(32%, 330px);
            padding: 0.72rem 0.82rem;
            border: 1px solid rgba(207, 242, 246, 0.22);
            border-radius: 14px;
            background: linear-gradient(135deg, rgba(5, 18, 31, 0.82), rgba(11, 42, 55, 0.62));
            box-shadow: 0 18px 36px rgba(0, 6, 14, 0.34);
            backdrop-filter: blur(10px);
        }

        .wfz-visual-stage-mentor strong,
        .wfz-visual-stage-mentor span {
            display: block;
        }

        .wfz-visual-stage-mentor strong {
            margin: 0.18rem 0;
            color: #ffffff;
            font-size: 1.05rem;
        }

        .wfz-visual-stage-mentor span {
            color: #a5bec9;
            font-size: 0.66rem;
        }

        .st-key-cash_game_scene_content:has(.wfz-visual-stage)
        [data-testid="stVerticalBlockBorderWrapper"],
        .st-key-cash_game_scene_content:has(.wfz-visual-stage)
        [data-testid="stForm"],
        .st-key-cash_game_scene_content:has(.wfz-visual-stage)
        [data-testid="stExpander"] {
            border-color: rgba(137, 220, 223, 0.18) !important;
            border-radius: 14px !important;
            background: rgba(7, 26, 42, 0.82) !important;
            box-shadow: 0 16px 36px rgba(0, 7, 16, 0.24);
            backdrop-filter: blur(13px);
        }

        .st-key-cash_game_scene_content:has(.wfz-visual-stage)
        .wfz-practice-scene,
        .st-key-cash_game_scene_content:has(.wfz-visual-stage)
        .wfz-practice-complete-scene {
            min-height: 0;
            background:
                linear-gradient(0deg, rgba(4, 16, 28, 0.98) 0 48%, rgba(4, 16, 28, 0.48) 76%, rgba(4, 16, 28, 0.15)),
                linear-gradient(90deg, rgba(5, 20, 34, 0.72), transparent 72%),
                url("/app/static/cash-game-mentor-03.png") center top / 100% auto no-repeat;
        }

        .st-key-cash_game_scene_content:has(.wfz-visual-stage)
        [role="radiogroup"] {
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 0.5rem;
        }

        .st-key-cash_game_scene_content:has(.wfz-visual-stage)
        [role="radiogroup"] > label {
            min-height: 4.2rem;
            margin: 0 !important;
            padding: 0.68rem !important;
            border: 1px solid rgba(135, 219, 221, 0.16);
            border-radius: 12px;
            background: linear-gradient(145deg, rgba(255,255,255,0.055), rgba(255,255,255,0.018));
            transition: transform 150ms ease, border-color 150ms ease, background 150ms ease;
        }

        .st-key-cash_game_scene_content:has(.wfz-visual-stage)
        [role="radiogroup"] > label:hover {
            transform: translateY(-2px);
            border-color: rgba(105, 229, 220, 0.52);
            background: rgba(45, 156, 157, 0.14);
        }

        .st-key-cash_game_scene_content:has(.wfz-visual-stage)
        [data-testid="stCheckbox"] {
            min-height: 4.3rem;
            margin-bottom: 0.5rem;
            padding: 0.62rem 0.7rem;
            border: 1px solid rgba(135, 219, 221, 0.16);
            border-radius: 12px;
            background: linear-gradient(145deg, rgba(255,255,255,0.05), rgba(255,255,255,0.015));
            transition: border-color 150ms ease, transform 150ms ease;
        }

        .st-key-cash_game_scene_content:has(.wfz-visual-stage)
        [data-testid="stCheckbox"]:hover {
            transform: translateY(-2px);
            border-color: rgba(105, 229, 220, 0.48);
        }

        .st-key-cash_office_hotspots {
            position: absolute;
            width: 1px;
            height: 1px;
            overflow: hidden;
            opacity: 0;
            pointer-events: none;
        }

        .st-key-cash_office_hotspots [data-testid="stCaptionContainer"] {
            display: none;
        }

        .st-key-cash_office_hotspots [data-testid="stHorizontalBlock"] {
            height: auto;
        }

        .st-key-cash_office_hotspots [data-testid="stColumn"] {
            display: flex;
            align-items: center;
            justify-content: center;
            height: auto;
            pointer-events: none;
        }

        .st-key-cash_office_hotspots .stButton > button {
            width: 100%;
            min-height: 82%;
            padding: 0.3rem !important;
            border-style: dashed !important;
            border-color: rgba(104, 229, 222, 0.18) !important;
            color: rgba(229, 251, 252, 0.48) !important;
            background: radial-gradient(circle, rgba(61, 214, 207, 0.12), transparent 62%) !important;
            box-shadow: none !important;
            font-size: 0.55rem !important;
            pointer-events: none;
            opacity: 0;
        }

        .st-key-cash_office_hotspots .stButton > button:hover {
            border-color: rgba(107, 236, 226, 0.66) !important;
            color: #ffffff !important;
            background: radial-gradient(circle, rgba(55, 205, 198, 0.34), rgba(6, 31, 45, 0.35) 68%) !important;
            box-shadow: 0 0 26px rgba(68, 223, 214, 0.22) !important;
            opacity: 1;
        }

        .wfz-concept-board {
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 0.62rem;
            margin: 0 0 0.75rem;
        }

        .wfz-concept-card {
            min-height: 9.6rem;
            padding: 0.85rem;
            border: 1px solid rgba(137, 220, 223, 0.18);
            border-radius: 16px;
            background: linear-gradient(145deg, rgba(7, 29, 47, 0.92), rgba(13, 55, 66, 0.76));
            box-shadow: 0 16px 34px rgba(0, 7, 16, 0.26);
            backdrop-filter: blur(13px);
        }

        .wfz-concept-card b {
            display: grid;
            width: 2.4rem;
            height: 2.4rem;
            place-items: center;
            margin-bottom: 0.72rem;
            border: 1px solid rgba(111, 231, 222, 0.34);
            border-radius: 50%;
            color: #83e9e1;
            font-size: 1.05rem;
            background: rgba(70, 188, 185, 0.10);
        }

        .wfz-concept-card strong,
        .wfz-concept-card span {
            display: block;
        }

        .wfz-concept-card strong {
            color: #f3fdff;
            font-size: 0.88rem;
        }

        .wfz-concept-card span {
            margin-top: 0.38rem;
            color: #9eb9c4;
            font-size: 0.66rem;
            line-height: 1.5;
        }

        .wfz-defense-dossier {
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 0.45rem;
            margin: 0.55rem 0 0.8rem;
        }

        .wfz-defense-evidence {
            display: grid;
            grid-template-columns: auto 1fr;
            gap: 0.55rem;
            align-items: start;
            min-height: 4.5rem;
            padding: 0.65rem;
            border: 1px solid rgba(137, 220, 223, 0.15);
            border-radius: 12px;
            color: #b8d0d8;
            background: linear-gradient(145deg, rgba(255,255,255,0.045), rgba(255,255,255,0.012));
            font-size: 0.64rem;
            line-height: 1.45;
        }

        .wfz-defense-evidence b {
            display: grid;
            width: 1.55rem;
            height: 1.55rem;
            place-items: center;
            border-radius: 7px;
            color: #79e2da;
            background: rgba(66, 181, 179, 0.13);
        }

        @media (max-width: 820px) {
            .st-key-cash_game_scene_content:has(.wfz-visual-stage) {
                padding: 46vh 0.72rem 5rem !important;
            }

            .wfz-visual-stage {
                height: 44vh;
                min-height: 44vh;
                bottom: auto;
            }

            .wfz-visual-stage > img {
                width: 100%;
                height: 100%;
                object-position: center 28%;
            }

            .wfz-visual-stage::before {
                background:
                    linear-gradient(0deg, #071726 0 5%, rgba(7,23,38,0.72) 38%, transparent 76%),
                    linear-gradient(90deg, rgba(4,15,27,0.56), transparent 66%);
            }

            .wfz-visual-stage-copy {
                top: 0.8rem;
                left: 0.7rem;
                width: calc(100% - 1.4rem);
            }

            .wfz-visual-stage-copy strong {
                max-width: 72%;
                font-size: clamp(1.35rem, 7vw, 2.1rem);
            }

            .wfz-visual-stage-copy p {
                display: none;
            }

            .wfz-visual-stage-mentor {
                right: 0.7rem;
                bottom: 0.65rem;
                width: min(72%, 300px);
                padding: 0.55rem 0.65rem;
            }

            .st-key-cash_game_scene_content:has(.wfz-visual-stage)
            [role="radiogroup"] {
                grid-template-columns: 1fr;
            }

            .wfz-concept-board {
                grid-template-columns: repeat(3, minmax(0, 1fr));
                margin-top: 0;
                gap: 0.35rem;
            }

            .wfz-concept-card {
                min-height: 8.1rem;
                padding: 0.58rem;
            }

            .wfz-concept-card b {
                width: 1.85rem;
                height: 1.85rem;
                margin-bottom: 0.45rem;
                font-size: 0.78rem;
            }

            .wfz-concept-card strong {
                font-size: 0.72rem;
            }

            .wfz-concept-card span {
                font-size: 0.56rem;
                line-height: 1.35;
            }

            .wfz-defense-dossier {
                grid-template-columns: 1fr;
            }

        }

        /* Stage 03 collision guard -------------------------------------------
           The practice scene also contains the shared visual-stage marker, so
           the visual-stage rules above used to reapply document-like padding
           to this fixed game board.  Keep the board model authoritative and
           reserve independent regions for mission copy, controls and timeline. */
        .st-key-cash_game_scene_content:has(.wfz-practice-scene) {
            overflow: hidden !important;
            padding: 0 !important;
        }

        @media (max-width: 820px) {
            .st-key-cash_game_scene_content:has(.wfz-practice-scene) {
                --wfz-practice-terminal-top: 9.5rem;
            }

            .wfz-practice-scene {
                min-height: 0 !important;
                background-position: 61% 44% !important;
            }

            .wfz-practice-mission {
                top: 0.55rem;
                left: 0.55rem;
                box-sizing: border-box;
                width: calc(100% - 1.1rem);
                max-height: 4.3rem;
                padding: 0.58rem 0.65rem;
            }

            .wfz-practice-mission p {
                display: none;
            }

            .wfz-practice-facts {
                top: 5.1rem;
                right: 0.55rem;
                left: 0.55rem;
                grid-template-columns: repeat(4, minmax(0, 1fr));
                gap: 0.25rem;
                width: auto;
            }

            .wfz-practice-fact {
                min-width: 0;
                padding: 0.42rem 0.32rem;
                text-align: center;
            }

            .wfz-practice-fact span {
                overflow: hidden;
                font-size: 0.48rem;
                text-overflow: ellipsis;
                white-space: nowrap;
            }

            .wfz-practice-fact strong {
                font-size: 0.67rem;
                white-space: nowrap;
            }

            .wfz-practice-flow,
            .wfz-practice-director {
                display: none;
            }

            .st-key-cash_game_scene_content:has(.wfz-practice-scene)
            [data-testid="stForm"] [data-testid="stHorizontalBlock"] {
                flex-direction: column !important;
                gap: 0.35rem !important;
            }

            .st-key-cash_game_scene_content:has(.wfz-practice-scene)
            [data-testid="stForm"] [data-testid="stColumn"] {
                flex: 1 1 auto !important;
                width: 100% !important;
            }

            .st-key-cash_game_scene_content:has(.wfz-practice-scene)
            [data-testid="stForm"],
            .st-key-cash_game_scene_content:has(.wfz-practice-scene)
            .st-key-cash_timing_order_terminal {
                top: var(--wfz-practice-terminal-top) !important;
                right: 0.55rem;
                bottom: 0.55rem;
                left: 0.55rem;
                width: auto;
                padding: 0.65rem 0.7rem 0.72rem;
            }

            .wfz-practice-complete-card {
                top: 0.55rem;
                right: 0.55rem;
                bottom: 5.2rem;
                left: 0.55rem;
                box-sizing: border-box;
                width: auto;
                max-height: none;
                padding: 0.85rem;
                transform: none;
            }

            .wfz-practice-complete-result {
                grid-template-columns: 1fr;
            }
        }

        /* Stage 03 component takeover --------------------------------------
           The visual component owns this scene's HUD and controls.  Scope the
           takeover to the live component marker so rename/reset/reward
           overlays keep the normal game HUD and their Streamlit controls. */
        .st-key-cash_game_shell:has(.st-key-cash_dual_clock_scene) {
            padding: 0 !important;
        }

        .st-key-cash_game_shell:has(.st-key-cash_dual_clock_scene)
        .wfz-game-screen,
        .st-key-cash_game_shell:has(.st-key-cash_dual_clock_scene)
        .st-key-cash_game_controls,
        .st-key-cash_game_shell:has(.st-key-cash_dual_clock_scene)
        .wfz-game-shell-footer {
            display: none !important;
        }

        .st-key-cash_game_shell:has(.st-key-cash_dual_clock_scene)
        > [data-testid="stLayoutWrapper"]:has(> .st-key-cash_game_scene_content),
        .st-key-cash_game_shell:has(.st-key-cash_dual_clock_scene)
        .st-key-cash_game_scene_content {
            position: absolute !important;
            inset: 0 !important;
            box-sizing: border-box !important;
            width: 100% !important;
            height: 100% !important;
            min-height: 0 !important;
            margin: 0 !important;
            padding: 0 !important;
            overflow: hidden !important;
        }

        .st-key-cash_game_scene_content:has(.st-key-cash_dual_clock_scene)
        > [data-testid="stLayoutWrapper"],
        .st-key-cash_game_scene_content:has(.st-key-cash_dual_clock_scene)
        > [data-testid="stVerticalBlock"],
        .st-key-cash_dual_clock_scene,
        .st-key-cash_dual_clock_scene > [data-testid="stLayoutWrapper"],
        .st-key-cash_dual_clock_scene [data-testid="stVerticalBlock"] {
            box-sizing: border-box !important;
            width: 100% !important;
            height: 100% !important;
            min-height: 0 !important;
            margin: 0 !important;
            padding: 0 !important;
            overflow: hidden !important;
        }

        .st-key-cash_dual_clock_scene {
            position: absolute !important;
            inset: 0 !important;
        }

        /* Stage 04 component takeover. The marker exists only while the live
           office component is mounted, so rename/reset/reward overlays regain
           the standard Streamlit HUD and confirmation controls. */
        .st-key-cash_game_shell:has(.st-key-cash_office_search_scene_v2) {
            padding: 0 !important;
        }

        .st-key-cash_game_shell:has(.st-key-cash_office_search_scene_v2)
        .wfz-game-screen,
        .st-key-cash_game_shell:has(.st-key-cash_office_search_scene_v2)
        .st-key-cash_game_controls,
        .st-key-cash_game_shell:has(.st-key-cash_office_search_scene_v2)
        .wfz-game-shell-footer {
            display: none !important;
        }

        .st-key-cash_game_shell:has(.st-key-cash_office_search_scene_v2)
        > [data-testid="stLayoutWrapper"]:has(> .st-key-cash_game_scene_content),
        .st-key-cash_game_shell:has(.st-key-cash_office_search_scene_v2)
        .st-key-cash_game_scene_content {
            position: absolute !important;
            inset: 0 !important;
            box-sizing: border-box !important;
            width: 100% !important;
            height: 100% !important;
            min-height: 0 !important;
            margin: 0 !important;
            padding: 0 !important;
            overflow: hidden !important;
        }

        .st-key-cash_game_scene_content:has(.st-key-cash_office_search_scene_v2)
        > [data-testid="stLayoutWrapper"],
        .st-key-cash_game_scene_content:has(.st-key-cash_office_search_scene_v2)
        > [data-testid="stVerticalBlock"],
        .st-key-cash_office_search_scene_v2,
        .st-key-cash_office_search_scene_v2
        > [data-testid="stLayoutWrapper"],
        .st-key-cash_office_search_scene_v2 [data-testid="stVerticalBlock"] {
            box-sizing: border-box !important;
            width: 100% !important;
            height: 100% !important;
            min-height: 0 !important;
            margin: 0 !important;
            padding: 0 !important;
            overflow: hidden !important;
        }

        .st-key-cash_office_search_scene_v2 {
            position: absolute !important;
            inset: 0 !important;
        }

        /* Stage 05--07 component takeover.  The marker is mounted only for
           the live evidence laboratory, so rename/reset/reward overlays keep
           the regular Streamlit HUD and confirmation controls. */
        .st-key-cash_game_shell:has(.st-key-cash_evidence_lab_scene) {
            padding: 0 !important;
        }

        .st-key-cash_game_shell:has(.st-key-cash_evidence_lab_scene)
        .wfz-game-screen,
        .st-key-cash_game_shell:has(.st-key-cash_evidence_lab_scene)
        .st-key-cash_game_controls,
        .st-key-cash_game_shell:has(.st-key-cash_evidence_lab_scene)
        .wfz-game-shell-footer {
            display: none !important;
        }

        .st-key-cash_game_shell:has(.st-key-cash_evidence_lab_scene)
        > [data-testid="stLayoutWrapper"]:has(> .st-key-cash_game_scene_content),
        .st-key-cash_game_shell:has(.st-key-cash_evidence_lab_scene)
        .st-key-cash_game_scene_content {
            position: absolute !important;
            inset: 0 !important;
            box-sizing: border-box !important;
            width: 100% !important;
            height: 100% !important;
            min-height: 0 !important;
            margin: 0 !important;
            padding: 0 !important;
            overflow: hidden !important;
        }

        .st-key-cash_game_scene_content:has(.st-key-cash_evidence_lab_scene)
        > [data-testid="stLayoutWrapper"],
        .st-key-cash_game_scene_content:has(.st-key-cash_evidence_lab_scene)
        > [data-testid="stVerticalBlock"],
        .st-key-cash_evidence_lab_scene,
        .st-key-cash_evidence_lab_scene > [data-testid="stLayoutWrapper"],
        .st-key-cash_evidence_lab_scene [data-testid="stVerticalBlock"] {
            box-sizing: border-box !important;
            width: 100% !important;
            height: 100% !important;
            min-height: 0 !important;
            margin: 0 !important;
            padding: 0 !important;
            overflow: hidden !important;
        }

        .st-key-cash_evidence_lab_scene {
            position: absolute !important;
            inset: 0 !important;
        }

        /* Stage 08 component takeover.  Keep this conditional on the live
           committee marker: rename/reset/reward overlays do not mount it and
           therefore retain the standard game HUD and Streamlit controls. */
        .st-key-cash_game_shell:has(.st-key-cash_defense_committee_scene) {
            padding: 0 !important;
        }

        .st-key-cash_game_shell:has(.st-key-cash_defense_committee_scene)
        .wfz-game-screen,
        .st-key-cash_game_shell:has(.st-key-cash_defense_committee_scene)
        .st-key-cash_game_controls,
        .st-key-cash_game_shell:has(.st-key-cash_defense_committee_scene)
        .wfz-game-shell-footer {
            display: none !important;
        }

        .st-key-cash_game_shell:has(.st-key-cash_defense_committee_scene)
        > [data-testid="stLayoutWrapper"]:has(> .st-key-cash_game_scene_content),
        .st-key-cash_game_shell:has(.st-key-cash_defense_committee_scene)
        .st-key-cash_game_scene_content {
            position: absolute !important;
            inset: 0 !important;
            box-sizing: border-box !important;
            width: 100% !important;
            height: 100% !important;
            min-height: 0 !important;
            margin: 0 !important;
            padding: 0 !important;
            overflow: hidden !important;
        }

        .st-key-cash_game_scene_content:has(.st-key-cash_defense_committee_scene)
        > [data-testid="stLayoutWrapper"],
        .st-key-cash_game_scene_content:has(.st-key-cash_defense_committee_scene)
        > [data-testid="stVerticalBlock"],
        .st-key-cash_defense_committee_scene,
        .st-key-cash_defense_committee_scene
        > [data-testid="stLayoutWrapper"],
        .st-key-cash_defense_committee_scene [data-testid="stVerticalBlock"] {
            box-sizing: border-box !important;
            width: 100% !important;
            height: 100% !important;
            min-height: 0 !important;
            margin: 0 !important;
            padding: 0 !important;
            overflow: hidden !important;
        }

        .st-key-cash_defense_committee_scene {
            position: absolute !important;
            inset: 0 !important;
        }

        /* Post-Stage-08 council takeover.  The component owns the nine-seat
           room, inventory and toolbar.  Control/reward overlays do not mount
           this marker, so they automatically regain the normal game shell. */
        .st-key-cash_game_shell:has(.st-key-cash_mentor_council_scene) {
            padding: 0 !important;
        }

        .st-key-cash_game_shell:has(.st-key-cash_mentor_council_scene)
        .wfz-game-screen,
        .st-key-cash_game_shell:has(.st-key-cash_mentor_council_scene)
        .st-key-cash_game_controls,
        .st-key-cash_game_shell:has(.st-key-cash_mentor_council_scene)
        .wfz-game-shell-footer {
            display: none !important;
        }

        .st-key-cash_game_shell:has(.st-key-cash_mentor_council_scene)
        > [data-testid="stLayoutWrapper"]:has(> .st-key-cash_game_scene_content),
        .st-key-cash_game_shell:has(.st-key-cash_mentor_council_scene)
        .st-key-cash_game_scene_content {
            position: absolute !important;
            inset: 0 !important;
            box-sizing: border-box !important;
            width: 100% !important;
            height: 100% !important;
            min-height: 0 !important;
            margin: 0 !important;
            padding: 0 !important;
            overflow: hidden !important;
        }

        .st-key-cash_game_scene_content:has(.st-key-cash_mentor_council_scene)
        > [data-testid="stLayoutWrapper"],
        .st-key-cash_game_scene_content:has(.st-key-cash_mentor_council_scene)
        > [data-testid="stVerticalBlock"],
        .st-key-cash_mentor_council_scene,
        .st-key-cash_mentor_council_scene > [data-testid="stLayoutWrapper"],
        .st-key-cash_mentor_council_scene [data-testid="stVerticalBlock"] {
            box-sizing: border-box !important;
            width: 100% !important;
            height: 100% !important;
            min-height: 0 !important;
            margin: 0 !important;
            padding: 0 !important;
            overflow: hidden !important;
        }

        .st-key-cash_mentor_council_scene {
            position: absolute !important;
            inset: 0 !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def show_product_identity() -> None:
    """Render the product brand and developer attribution."""
    st.markdown(
        """
        <section class="wfz-hero">
            <div class="wfz-hero-grid">
                <div>
                    <div class="wfz-kicker">
                        FANGZHENG AI · FROM TICKER TO TRACEABLE RESEARCH
                    </div>
                    <h1 class="wfz-title">
                        从一个股票代码开始<br><span>完成一轮可追溯公司研究</span>
                    </h1>
                    <p class="wfz-subtitle">
                        面向个人投资者、初级分析人员和金融学生的 A 股初步研究
                        工作台。输入公司名称或股票代码，系统把分散在行情、公告
                        和年报中的公开信息接成一条研究链，计算关键指标、指出
                        值得继续核验的问题，并形成附来源的研究底稿。
                    </p>
                    <div class="wfz-badges">
                        <span class="wfz-badge">一个代码统一入口</span>
                        <span class="wfz-badge">官方公开资料</span>
                        <span class="wfz-badge">PYTHON 确定性计算</span>
                        <span class="wfz-badge">来源与页码溯源</span>
                        <span class="wfz-badge">不提供投资建议</span>
                    </div>
                    <div class="wfz-author">
                        <div class="wfz-monogram">WFZ</div>
                        <div>
                            <span class="wfz-author-label">
                                DESIGNED &amp; DEVELOPED BY
                            </span>
                            <span class="wfz-author-name">
                                王方正 · Durham University
                            </span>
                        </div>
                    </div>
                </div>
                <aside class="wfz-terminal">
                    <div class="wfz-terminal-head">
                        <span>RESEARCH PIPELINE</span>
                        <span class="wfz-live">SYSTEM READY</span>
                    </div>
                    <div class="wfz-terminal-row">
                        <span class="wfz-terminal-index">01</span>
                        <div>
                            <div class="wfz-terminal-label">建立标的档案</div>
                            <div class="wfz-terminal-detail">身份 · 行情 · 公告 · 年报</div>
                        </div>
                        <span class="wfz-terminal-status">COLLECT</span>
                    </div>
                    <div class="wfz-terminal-row">
                        <span class="wfz-terminal-index">02</span>
                        <div>
                            <div class="wfz-terminal-label">分析并提出问题</div>
                            <div class="wfz-terminal-detail">指标 · 异动 · 趋势 · 比较</div>
                        </div>
                        <span class="wfz-terminal-status">ANALYSE</span>
                    </div>
                    <div class="wfz-terminal-row">
                        <span class="wfz-terminal-index">03</span>
                        <div>
                            <div class="wfz-terminal-label">形成可复核底稿</div>
                            <div class="wfz-terminal-detail">发现 · 来源 · 页码 · 局限</div>
                        </div>
                        <span class="wfz-terminal-status">DELIVER</span>
                    </div>
                </aside>
            </div>
        </section>
        """,
        unsafe_allow_html=True,
    )


def show_platform_identity() -> None:
    """Introduce the two connected halves of the platform."""
    st.markdown(
        """
        <section class="wfz-platform-hero">
            <div class="wfz-platform-kicker">
                FANGZHENG AI · FINANCIAL RESEARCH LAB
            </div>
            <h1 class="wfz-platform-title">
                别急着下结论<br><span>先把证据找齐。</span>
            </h1>
            <p class="wfz-platform-subtitle">
                在案件中练习金融判断，在真实公开数据中验证推理——
                两条路径，训练同一种能力：用证据读懂一家公司。
            </p>
        </section>
        """,
        unsafe_allow_html=True,
    )


def show_platform_modules() -> None:
    """Render the platform's two primary and connected entry points."""
    game_column, research_column = st.columns(2)
    with game_column:
        st.markdown(
            """
            <article class="wfz-module-card wfz-module-card--game">
                <div class="wfz-module-number">MODULE 01 / LEARN BY DOING</div>
                <h2>《消失的现金》</h2>
                <p>
                    一桩财务迷案，一场不靠猜的研究训练。搜查材料、识别干扰、
                    拼接证据。到了审查委员会，你有三次容错；直觉可以进场，
                    但必须由证据买单。
                </p>
                <div class="wfz-module-path">九幕连贯剧情 · 不能跳关 · 错误只退当前动作</div>
            </article>
            """,
            unsafe_allow_html=True,
        )
        if st.button(
            "进入第一案",
            type="primary",
            width="stretch",
            key="home_to_game_hub",
        ):
            _switch_page("game")

    with research_column:
        st.markdown(
            """
            <article class="wfz-module-card wfz-module-card--research">
                <div class="wfz-module-number">MODULE 02 / RESEARCH WITH EVIDENCE</div>
                <h2>研究案件</h2>
                <p>
                    输入公司名称或股票代码，把公开行情、官方公告、年度报告
                    和历史时点集中到同一张研究桌。少翻页面，多验证结论。
                </p>
                <div class="wfz-module-path">真实公开资料 · Python 计算 · 来源可追溯</div>
            </article>
            """,
            unsafe_allow_html=True,
        )
        if st.button(
            "进入研究案件",
            width="stretch",
            key="home_to_research_workspace",
        ):
            _switch_page("workspace")


def show_home_capabilities() -> None:
    """Explain the three connected jobs completed by the product."""
    st.markdown(
        """
        <div class="wfz-section-label">
            网站能完成什么 · WHAT IT DOES
        </div>
        <div class="wfz-capability-grid">
            <article class="wfz-capability">
                <div class="wfz-capability-number">01 / COLLECT</div>
                <h3>把核心资料接到同一入口</h3>
                <p>
                    核验公司身份，按需连接公开行情、官方公告和年度报告，
                    减少在多个网站之间反复检索和整理。
                </p>
            </article>
            <article class="wfz-capability">
                <div class="wfz-capability-number">02 / ANALYSE</div>
                <h3>把数据变成可继续核验的问题</h3>
                <p>
                    用 Python 计算财务趋势、收益、波动、成交和异动，
                    再由 Agent 连接公告、年报和历史情境进行质疑与解释。
                </p>
            </article>
            <article class="wfz-capability">
                <div class="wfz-capability-number">03 / DELIVER</div>
                <h3>输出一份可复核的研究底稿</h3>
                <p>
                    汇总关键发现、反方问题、来源链接、年报页码和证据缺口，
                    并可在下次回来时核验新增官方证据，支持下载后继续比较、
                    复盘或与他人讨论。
                </p>
            </article>
        </div>
        """,
        unsafe_allow_html=True,
    )


def show_home_value_proposition() -> None:
    """State the research problem, user outcome, and defensible advantages."""
    st.markdown(
        '<div class="wfz-section-label">'
        "产品用途与客户价值 · PURPOSE & VALUE"
        "</div>",
        unsafe_allow_html=True,
    )
    st.subheader("更快完成有证据的第一轮公司研究")
    st.write(
        "上市公司资料分散、年报篇幅长，而普通 AI 回答又可能混淆来源或"
        "生成无法核对的数字。本产品的目的，是把“寻找资料、计算指标、"
        "提出问题、回到原文核验、整理研究结果”连成一条统一流程。"
    )
    st.info(
        "用户最终得到的不是一个简单的‘好或不好’，而是一份知道数字从"
        "哪里来、哪些判断已有证据、哪些问题仍需继续调查的研究底稿。"
    )
    benefit_columns = st.columns(3)
    with benefit_columns[0].container(border=True):
        st.markdown("#### 减少前期资料整理")
        st.write(
            "用一个公司名称或代码进入统一研究流程，减少重复搜索、复制和"
            "手工计算，把时间留给真正的判断。"
        )
    with benefit_columns[1].container(border=True):
        st.markdown("#### 降低错误与遗漏风险")
        st.write(
            "数字由规则计算，结论保留来源和页码；数据不足或来源失败时"
            "明确提示，不把缺失值伪装成确定答案。"
        )
    with benefit_columns[2].container(border=True):
        st.markdown("#### 让研究可以复核和复用")
        st.write(
            "同一套框架可用于不同公司、不同年份和历史时点，方便比较、"
            "复盘、团队讨论和后续深入研究。"
        )

    st.markdown("#### 本产品真正的优势")
    st.write(
        "优势不在于拥有比 Wind 等商业数据库更多的数据，而在于把公开资料"
        "转化为一条透明、低成本、可审计的研究工作流：官方披露优先；"
        "Python 负责数字，AI 只负责基于证据解释和质疑；历史回看隔离未来"
        "信息；本机基准支持持续追踪新增证据；任何一条数据链失败都不会被"
        " AI 猜测补齐。"
    )


def show_home_research_scope() -> None:
    """State broad on-demand access and narrow audited depth separately."""
    try:
        catalog_audit = audit_financial_history_catalog()
    except ValueError:
        verified_stat = "深度案例正在进行独立核验"
        verified_names = "核验完成后才会进入深度研究目录"
    else:
        verified_stat = (
            f"{catalog_audit['company_count']} 家公司 · "
            f"{catalog_audit['financial_period_count']} 个财务期间 · "
            f"{catalog_audit['publication_vintage_count']} 个发布版本"
        )
        verified_names = " · ".join(
            case["company_name"] for case in catalog_audit["cases"]
        )

    st.markdown(
        f"""
        <div class="wfz-section-label">
            产品覆盖 · RESEARCH COVERAGE
        </div>
        <div class="wfz-scope-grid">
            <article class="wfz-scope-card">
                <div class="wfz-scope-label">01 / ON-DEMAND A-SHARE</div>
                <h3>A 股按需研究层</h3>
                <div class="wfz-scope-stat">沪 · 深 · 北交易所代码入口</div>
                <p>
                    输入公司名称或六位代码后，系统按需核验公司身份、公开日线、
                    官方公告和最近年报入口。资料不需要预先批量下载或永久保存；
                    每次结果以公开数据源当时的可用性为准。
                </p>
            </article>
            <article class="wfz-scope-card wfz-scope-card--verified">
                <div class="wfz-scope-label">02 / AUDITED DEEP-DIVE</div>
                <h3>已核验深度案例层</h3>
                <div class="wfz-scope-stat">{escape(verified_stat)}</div>
                <p>
                    只有通过公司身份、年度连续性、官方来源、年报页码和会计口径
                    检查的资料，才进入多年趋势与横向比较。
                </p>
                <div class="wfz-scope-names">
                    当前案例：{escape(verified_names)}
                </div>
            </article>
            <div class="wfz-scope-boundary">
                <strong>PRODUCT BOUNDARY / 产品边界</strong>
                <span>
                    本产品不是实时交易终端或商业金融数据库的替代品，不包含机构
                    内部路演与持仓资料，也不生成股价预测或买卖建议。
                </span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def show_chinese_user_guide() -> None:
    """Offer the companion Chinese guide inside the product."""
    with st.expander("📘 中文使用说明书"):
        st.write(
            "说明书包含产品功能、操作步骤、三分钟产品导览、"
            "安全边界和常见问题。"
        )
        try:
            guide_text = CHINESE_USER_GUIDE_PATH.read_text(
                encoding="utf-8"
            )
        except OSError:
            st.warning("中文说明书暂时无法读取。")
            return

        st.download_button(
            "下载中文使用说明书（Markdown）",
            data=guide_text,
            file_name="WFZ_中国上市公司研究Agent_中文使用说明.md",
            mime="text/markdown",
            width="stretch",
        )


@st.cache_data(ttl=3600, max_entries=1, show_spinner=False)
def load_a_share_directory() -> pd.DataFrame:
    """Cache the public company directory for one hour."""
    return fetch_company_directory()


@st.cache_data(ttl=3600, max_entries=4, show_spinner=False)
def load_a_share_history(
    code: str,
    start_date_text: str,
    end_date_text: str,
    adjust: str,
) -> pd.DataFrame:
    """Cache one validated K-line request for one hour."""
    return fetch_market_history(
        code=code,
        start_date=date.fromisoformat(start_date_text),
        end_date=date.fromisoformat(end_date_text),
        adjust=adjust,
    )


@st.cache_data(ttl=600, max_entries=2, show_spinner=False)
def load_limit_up_pool(trade_date_text: str) -> pd.DataFrame:
    """Cache one recent daily limit-up pool for ten minutes."""
    return fetch_limit_up_pool(date.fromisoformat(trade_date_text))


@st.cache_data(ttl=3600, max_entries=4, show_spinner=False)
def load_company_announcements(
    code: str,
    start_date_text: str,
    end_date_text: str,
    category: str = "",
) -> pd.DataFrame:
    """Cache official disclosure metadata for one hour."""
    return fetch_announcements(
        code=code,
        start_date=date.fromisoformat(start_date_text),
        end_date=date.fromisoformat(end_date_text),
        category=category,
    )


@st.cache_data(ttl=3600, max_entries=12, show_spinner=False)
def load_public_financial_history(code: str, name: str, observed_date: str) -> dict:
    """Cache bounded current-vintage data; date key prevents midnight reuse."""
    return fetch_public_financial_history(build_company_identity(code, name))


def _remember_public_financial_history(history: Mapping) -> None:
    history = validate_public_financial_history(history)
    stored = dict(st.session_state.get("_wfz_public_financial_histories", {}))
    code = history["company"]["canonical_code"]
    stored.pop(code, None)
    stored[code] = history
    st.session_state["_wfz_public_financial_histories"] = dict(list(stored.items())[-5:])


def _matching_public_financial_history(company: CompanyIdentity) -> dict | None:
    raw = st.session_state.get("_wfz_public_financial_histories", {}).get(company["canonical_code"])
    if raw is None:
        return None
    try:
        result = validate_public_financial_history(raw)
    except (ValueError, TypeError, KeyError):
        return None
    if result["company"]["canonical_code"] != company["canonical_code"] or result["fetched_at"][:10] != _utc_today().isoformat():
        return None
    return result


def _write_public_financial_to_research_case(company: CompanyIdentity, history: Mapping) -> str:
    if not _research_case_write_ready():
        raise ValueError("本机案件仍在读取或保存，请稍后再写入。")
    original = _research_case_store_snapshot()
    working, case = _ensure_company_research_case(original, company)
    patch = build_public_financial_case_patch(case, history, emitted_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    updated = _reduce_research_case_command(working, "apply_patch", patch=patch)
    _stage_research_case_store(updated, base_store_revision=int(original["store_revision"]))
    return patch["artifact"]["artifact_id"]


def _write_public_reconciliation_to_research_case(company, history, snapshot) -> str:
    if not _research_case_write_ready():
        raise ValueError("本机案件尚未读完或仍有更新在保存，请稍后再试。")
    original = _research_case_store_snapshot()
    working, case = _ensure_company_research_case(original, company)
    patch = build_public_reconciliation_case_patch(case, history, snapshot,
        emitted_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    updated = _reduce_research_case_command(working, "apply_patch", patch=patch)
    _stage_research_case_store(updated, base_store_revision=int(original["store_revision"]))
    return patch["artifact"]["artifact_id"]


def _render_public_financial_save_notice(company) -> None:
    notice = st.session_state.get("_wfz_public_financial_save_notice")
    if not isinstance(notice, Mapping) or notice.get("code") != company["canonical_code"]:
        return
    if RESEARCH_CASE_PENDING_SESSION_KEY in st.session_state:
        st.info("正在等待浏览器确认保存，请暂勿关闭页面。")
        return
    stored = _research_case_store_snapshot()
    present = any(a["artifact_id"] == notice.get("artifact_id")
                  for case in stored["cases"].values() if case["company"]["canonical_code"] == notice["code"]
                  for a in case["artifacts"])
    if present and st.session_state.get(RESEARCH_CASE_STORAGE_STATUS_KEY) == "available":
        st.success("浏览器已确认保存到本机研究案件；该记录仍是待核验分析。")
    elif present:
        st.warning("分析暂存于当前会话；浏览器本机存储不可用，关闭页面后可能丢失，请下载备份。")
    else:
        st.warning("未能确认这份记录已保存，可能存在标签页冲突；请检查案件后重试。")


def _public_financial_column_config() -> dict:
    return {"年度": st.column_config.NumberColumn(format="%d"),
            **{label + "（亿元）": st.column_config.NumberColumn(format="%.4f") for _, label in AMOUNT_FIELDS.values()}}


def _public_financial_display_rows(history: Mapping) -> list[dict]:
    return [{
        "年度": p["period_year"],
        **{label + "（亿元）": p[key] / 100_000_000 if p[key] is not None else None for key, (_, label) in AMOUNT_FIELDS.items()},
        "公告日期": p["published_date"], "源版本日期": p["updated_date"],
        "资产勾稽": {"passed": "通过（非审计）", "failed": "不一致", "unavailable": "缺字段"}[p["balance_check"]],
    } for p in history["points"]]


def _render_public_financial_panel(company: CompanyIdentity, *, key_prefix: str) -> None:
    """Offer the same bounded analysis to any valid SH/SZ/BJ company code."""
    _render_public_financial_save_notice(company)
    st.subheader("当前公司 · 多年公开财务分析")
    st.caption("按需获取最多六个完整年度，人民币元换算为亿元展示；公开源候选与已核验案例分开展示。")
    if st.button("获取或刷新当前公司年度财务", key=f"{key_prefix}_fetch", type="primary", width="stretch"):
        st.session_state.pop("_wfz_public_financial_save_notice", None)
        stored = dict(st.session_state.get("_wfz_public_financial_histories", {}))
        stored.pop(company["canonical_code"], None)
        st.session_state["_wfz_public_financial_histories"] = stored
        try:
            with st.spinner("正在获取年度财务并核对公司、期间和口径……"):
                # Explicit refresh bypasses only this company's cached entry.
                load_public_financial_history.clear(company["code"], company["name"], _utc_today().isoformat())
                history = load_public_financial_history(company["code"], company["name"], _utc_today().isoformat())
                _remember_public_financial_history(history)
        except (DataSourceError, ValueError) as error:
            st.error(str(error))
            st.info("可进入年报与证据页面上传官方报告；本次不展示旧结果冒充刷新成功。")
    history = _matching_public_financial_history(company)
    if history is None:
        st.info("点击上方按钮后开始取数；进入页面本身不发起网络请求。")
        return
    if st.button("用官方年报核对这些数字", key=f"{key_prefix}_verify", width="stretch"):
        _store_selected_company(company)
        _switch_page("financial_snapshot")
    st.warning(history["limitation"])
    st.caption(f"数据源记录公司：{history['source_rows'][-1]['SECURITY_NAME_ABBR']}｜机构类型：{history['points'][-1]['org_type']}｜取数：{history['fetched_at']}")
    st.link_button("查看公开财务来源（非官方年报）", history["source_url"])
    st.dataframe(pd.DataFrame(_public_financial_display_rows(history)), hide_index=True, width="stretch", column_config=_public_financial_column_config())
    chart_rows = [{"年度": str(p["period_year"]), **{AMOUNT_FIELDS[key][1]: p[key] / 100_000_000 if p[key] is not None else None for key in ("revenue", "net_profit", "operating_cash_flow")}} for p in history["points"]]
    for column, key in zip(st.columns(3), ("revenue", "net_profit", "operating_cash_flow"), strict=True):
        with column:
            label = AMOUNT_FIELDS[key][1]
            st.caption(label + "（亿元；缺失值留空）")
            st.line_chart(pd.DataFrame(chart_rows).set_index("年度")[[label]], width="stretch")
    latest = history["points"][-1]
    growth_rows = [{"指标": AMOUNT_FIELDS[key][1], "同比": _format_percent(latest[key + "_growth"]),
                    "金额变化（元）": latest[key + "_change"]} for key in ("revenue", "net_profit", "operating_cash_flow")]
    st.dataframe(pd.DataFrame(growth_rows), hide_index=True, width="stretch", column_config={"金额变化（元）": st.column_config.NumberColumn(format="%.2f")})
    st.caption("同比仅比较相邻完整年度且基期大于零；负数或零基期保留金额变化，不输出误导性增长率。")
    if latest["sector_metrics_percent"]:
        st.subheader("金融机构专用指标（公开源披露值，单位%）")
        st.dataframe(pd.DataFrame([{"指标": key, "披露值（%）": value} for key, value in latest["sector_metrics_percent"].items()]), hide_index=True, width="stretch")
    for note in history["observations"]:
        st.info(note)
    for issue in history["issues"]:
        st.warning(issue)
    st.download_button("下载公开财务分析（待核验）", render_public_financial_report(history).encode("utf-8"),
                       file_name=f"{company['code']}_public_financial.html", mime="text/html", key=f"{key_prefix}_html", width="stretch")
    st.download_button("下载来源字段与计算 JSON", json.dumps(history, ensure_ascii=False, allow_nan=False, indent=2),
                       file_name=f"{company['code']}_public_financial.json", mime="application/json", key=f"{key_prefix}_json", width="stretch")
    if st.button("将公开财务分析加入研究案件", disabled=not _research_case_write_ready(), key=f"{key_prefix}_case", width="stretch"):
        try:
            artifact_id = _write_public_financial_to_research_case(company, history)
        except (ValueError, KeyError, TypeError) as error:
            st.error(f"写入案件失败：{error}")
        else:
            st.session_state["_wfz_public_financial_save_notice"] = {"code": company["canonical_code"], "artifact_id": artifact_id}
            st.rerun()


def _render_public_company_comparison() -> None:
    st.caption("输入2至5个A股代码，以共同完整年度比较；非预置公司也可使用。")
    with st.form("public_company_comparison"):
        codes_text = st.text_input("比较公司代码（逗号或空格分隔）", value="")
        requested = st.form_submit_button("获取公开数据并比较", width="stretch")
    if requested:
        st.session_state.pop("_wfz_public_comparison", None)
        try:
            codes = list(dict.fromkeys(re.split(r"[\s,，;；]+", codes_text.strip())))
            if not 2 <= len(codes) <= 5:
                raise ValueError("请输入2至5个不同的六位A股代码。")
            companies = [build_company_identity(code) for code in codes]
            histories = []
            with st.spinner("正在逐家取数并核对共同年度……"):
                for company in companies:
                    history = load_public_financial_history(company["code"], company["name"], _utc_today().isoformat())
                    histories.append(history)
                    _remember_public_financial_history(history)
            comparison = compare_public_financial_histories(histories)
            st.session_state["_wfz_public_comparison"] = histories
        except (ValueError, DataSourceError) as error:
            st.error(str(error))
    histories = st.session_state.get("_wfz_public_comparison")
    if not histories:
        return
    if any(item["fetched_at"][:10] != _utc_today().isoformat() for item in histories):
        st.info("比较结果来自先前日期，请重新取数。")
        return
    initial = compare_public_financial_histories(histories)
    year = st.selectbox("共同财务年度", list(reversed(initial["common_years"])), key="public_comparison_year")
    result = compare_public_financial_histories(histories, year)
    rows = []
    for item, history in zip(result["rows"], histories, strict=True):
        name = history["source_rows"][-1]["SECURITY_NAME_ABBR"]
        rows.append({"公司": name, "代码": item["company"]["canonical_code"], "机构类型": item["org_type"],
                     **{label + "（亿元）": item[key] / 100_000_000 if item[key] is not None else None for key, (_, label) in AMOUNT_FIELDS.items()},
                     "公告日": item["published_date"]})
        st.link_button(f"{name} 公开源", history["source_url"])
    st.warning(result["limitation"])
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    st.download_button("下载共同年度比较 CSV（待核验）", pd.DataFrame(rows).map(lambda v: "\'" + v if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@")) else v).to_csv(index=False).encode("utf-8-sig"),
                       file_name=f"public_company_comparison_{year}.csv", mime="text/csv", width="stretch")


def _fetch_company_research_sources_concurrently(
    code: str,
    start_date_text: str,
    end_date_text: str,
    adjust: str,
) -> tuple[
    pd.DataFrame | None,
    pd.DataFrame | None,
    str | None,
    str | None,
]:
    """Fetch independent market and disclosure sources in parallel.

    The two public requests do not depend on each other.  Running them with a
    bounded two-worker pool reduces the first-run wall time from their sum to
    roughly the slower request while preserving separate failure messages.
    """
    start_date = date.fromisoformat(start_date_text)
    end_date = date.fromisoformat(end_date_text)
    with ThreadPoolExecutor(
        max_workers=2,
        thread_name_prefix="wfz-research",
    ) as executor:
        market_future = executor.submit(
            fetch_market_history,
            code,
            start_date,
            end_date,
            adjust=adjust,
        )
        announcement_future = executor.submit(
            fetch_announcements,
            code,
            start_date,
            end_date,
        )

        market_frame: pd.DataFrame | None = None
        announcement_frame: pd.DataFrame | None = None
        market_error: str | None = None
        announcement_error: str | None = None
        try:
            market_frame = market_future.result()
        except (DataSourceError, ValueError) as error:
            market_error = str(error)
        try:
            announcement_frame = announcement_future.result()
        except (DataSourceError, ValueError) as error:
            announcement_error = str(error)

    return (
        market_frame,
        announcement_frame,
        market_error,
        announcement_error,
    )


@st.cache_data(ttl=3600, max_entries=4, show_spinner=False)
def load_company_research_sources(
    code: str,
    start_date_text: str,
    end_date_text: str,
    adjust: str = "qfq",
) -> tuple[
    pd.DataFrame | None,
    pd.DataFrame | None,
    str | None,
    str | None,
]:
    """Cache one bounded parallel source bundle for company research."""
    return _fetch_company_research_sources_concurrently(
        code,
        start_date_text,
        end_date_text,
        adjust,
    )


def load_official_annual_report(announcement_url: str) -> bytes:
    """Download one bounded official PDF without retaining the raw bytes."""
    return download_official_pdf(
        announcement_url,
        max_bytes=GENERAL_OFFICIAL_PDF_MAX_BYTES,
    )


def show_compact_page_header(
    section: str,
    title: str,
    description: str,
) -> None:
    """Render a consistent subpage heading without repeating the home hero."""
    st.markdown(
        f"""
        <section class="wfz-page-intro">
            <div class="wfz-section-label">{escape(section)}</div>
            <h1>{escape(title)}</h1>
            <p>{escape(description)}</p>
        </section>
        """,
        unsafe_allow_html=True,
    )


def _build_research_run_summary(
    elapsed_seconds: float,
    source_states: Mapping[str, bool],
) -> str:
    """Describe run time and source availability without implying quality."""
    source_summary = "｜".join(
        f"{label}：{'正常' if available else '暂不可用'}"
        for label, available in source_states.items()
    )
    return (
        f"本次处理用时 {elapsed_seconds:.1f} 秒｜数据链状态："
        f"{source_summary}。一小时内重复研究通常会复用缓存。"
    )


def _show_research_run_summary(
    elapsed_seconds: float,
    source_states: Mapping[str, bool],
) -> None:
    """Render one compact and consistent research-run receipt."""
    st.caption(
        _build_research_run_summary(elapsed_seconds, source_states)
    )


def _write_run_status(run_status: object | None, message: str) -> None:
    """Write a stage only when Streamlit created a live status container."""
    writer = getattr(run_status, "write", None)
    if callable(writer):
        writer(message)


def _update_run_status(
    run_status: object | None,
    *,
    label: str,
    state: str,
    expanded: bool,
) -> None:
    """Update live UI status while remaining safe in bare test mode."""
    updater = getattr(run_status, "update", None)
    if callable(updater):
        updater(label=label, state=state, expanded=expanded)


def show_product_footer() -> None:
    """Render the common developer attribution and product boundary."""
    st.markdown(
        """
        <div class="wfz-footer">
            <strong>FANGZHENG AI 金融研究实验室</strong> · 产品设计与研发：
            <strong>王方正 · Durham University</strong><br>
            通过剧情训练与真实公司研究培养有证据边界的金融判断；
            面向可追溯研究与金融证据思维训练，不构成投资建议。
        </div>
        """,
        unsafe_allow_html=True,
    )


_RESEARCH_COLLECTIONS = (
    {
        "title": "01｜发现研究对象",
        "sidebar_title": "发现研究对象",
        "description": (
            "还没有确定研究对象，或需要安排已经关注公司的研究顺序时使用。"
        ),
        "flow": "涨停板发现候选 → 自选股队列安排研究优先级",
        "tools": (
            ("查看每日涨停板", "limit_up"),
            ("扫描自选股任务队列", "radar"),
        ),
    },
    {
        "title": "02｜完成公司初研",
        "sidebar_title": "完成公司初研",
        "description": (
            "已经确定公司，希望先建立身份、行情、公告和年报的整体认识。"
        ),
        "flow": "公司与公告概览 → 一键汇总核心证据链",
        "tools": (
            ("查看公司与公告概览", "company"),
            ("运行一键综合研究", "comprehensive"),
        ),
    },
    {
        "title": "03｜调查市场事件",
        "sidebar_title": "调查市场事件",
        "description": (
            "判断价格、成交和换手发生了什么，并检查当时有哪些公开信息。"
        ),
        "flow": "K线 → 成交与换手 → 异动识别 → 回到历史时点复盘",
        "tools": (
            ("查看K线与市场表现", "market"),
            ("分析成交量与换手率", "volume_turnover"),
            ("调查市场异动", "anomaly"),
            ("进入历史时点复盘", "historical"),
        ),
    },
    {
        "title": "04｜核验财务证据",
        "sidebar_title": "核验财务证据",
        "description": (
            "从年报原文核验财务变化、跨年趋势、公司差异或异常原因。"
        ),
        "flow": "年报快照 → 原文证据 → 多年趋势 → 异常与横向比较",
        "tools": (
            ("生成最新年报财务快照", "financial_snapshot"),
            ("核验年报原文与证据", "annual"),
            ("查看多年财务趋势", "financial_trend"),
            ("解释财务异常", "financial_anomaly"),
            ("进行跨公司横向比较", "comparison"),
        ),
    },
    {
        "title": "05｜跟踪与治理研究",
        "sidebar_title": "跟踪与治理研究",
        "description": (
            "延续已经开始的研究，维护判断，并审查方法与数据边界。"
        ),
        "flow": "核验新增证据 → 更新结论 → 审查方法 → 扩展深度案例",
        "tools": (
            ("核验上次研究后的新证据", "evidence_delta"),
            ("维护研究结论账本", "thesis_ledger"),
            ("查看负责任 AI 与控制", "methodology"),
            ("扩展已核验公司目录（高级）", "onboarding"),
        ),
    },
)


_RESEARCH_CASE_MODULE_PAGES = {
    "company_research": "company",
    "comprehensive_research": "comprehensive",
    "market_activity": "market",
    "financial_snapshot": "financial_snapshot",
    "annual_report": "annual",
    "financial_trend": "financial_trend",
    "historical_lens": "historical",
    "evidence_delta": "evidence_delta",
    "research_thesis": "thesis_ledger",
}


_RESEARCH_CASE_QUESTION_LABELS = {
    "recent_events": "最近发生了什么",
    "market_change": "市场发生了什么变化",
    "financial_quality": "财务质量如何",
    "point_in_time": "当时能够知道什么",
    "research_judgement": "当前研究判断是什么",
}


def _research_collection_for_page(page_name: str) -> int | None:
    """Return the research collection containing one hidden tool page."""
    for index, collection in enumerate(_RESEARCH_COLLECTIONS):
        if any(
            target == page_name
            for _, target in collection["tools"]
        ):
            return index
    return None


def _current_page_name(
    current_page: object,
    page_registry: Mapping[str, object],
) -> str | None:
    """Resolve the registry key for the Page selected by ``st.navigation``."""
    for page_name, page in page_registry.items():
        if page is current_page:
            return page_name

    # Streamlit normally returns one of the registered Page objects. The URL
    # fallback keeps this helper testable and robust if that implementation
    # detail changes in a later compatible release.
    current_url = getattr(current_page, "url_path", None)
    for page_name, page in page_registry.items():
        if getattr(page, "url_path", None) == current_url:
            return page_name
    return None


def _render_research_sidebar_navigation(
    current_page: object,
    page_registry: Mapping[str, object],
) -> None:
    """Show task-group links only inside the listed-company research branch."""
    current_page_name = _current_page_name(current_page, page_registry)
    research_page_names = {
        "workspace",
        "research_terminal",
        *(
            target
            for collection in _RESEARCH_COLLECTIONS
            for _, target in collection["tools"]
        ),
    }
    if current_page_name not in research_page_names:
        return

    active_collection = _research_collection_for_page(
        current_page_name or ""
    )
    with st.sidebar:
        st.markdown("**研究子任务**")
        st.page_link(
            page_registry["workspace"],
            label="返回研究案件",
            icon="🏛️",
            width="stretch",
        )
        for index, collection in enumerate(_RESEARCH_COLLECTIONS):
            with st.expander(
                str(collection["sidebar_title"]),
                expanded=index == active_collection,
            ):
                for label, target in collection["tools"]:
                    st.page_link(
                        page_registry[target],
                        label=label,
                        width="stretch",
                    )


def _page_target(name: str) -> object | None:
    """Return a page object registered by the main navigation."""
    registry = st.session_state.get("_wfz_page_registry", {})
    return registry.get(name) if isinstance(registry, dict) else None


def _switch_page(name: str) -> None:
    """Navigate between function-backed Streamlit pages when available."""
    target = _page_target(name)
    if target is not None:
        st.switch_page(target)


def _advance_game(stage: str) -> None:
    """Persist one legitimate transition inside the canonical game screen."""
    st.session_state["cash_case_stage"] = stage
    # Scenes no longer own Streamlit URLs: one rerun changes the scene without
    # leaving ``消失的现金``.
    st.rerun()


_CASH_GAME_BACK_STAGES = {
    "practice": "briefing",
    "timing_completed": "practice",
    "completed": "practice",
    "investigation": "practice",
    "reading": "investigation",
    "cross_check": "reading",
    "evidence": "cross_check",
    "evidence_completed": "cross_check",
    "defense": "evidence_completed",
    "case_completed": "evidence_completed",
    "migration": "case_completed",
    "migration_completed": "migration",
}


def _normalise_game_player_name(value: object) -> str:
    """Return one safe, single-line alias accepted by the game UI."""
    if not isinstance(value, str):
        return ""
    return " ".join(value.strip().split())[:12]


def _clear_cash_game_round_state() -> None:
    """Clear one run while preserving unrelated research and browser state."""
    clear_cash_game_progress_state(st.session_state)
    game_widget_prefixes = (
        "cash_timing_",
        "cash_case_",
        "cash_dual_clock_",
        "_wfz_cash_dual_clock_",
        "cash_mentor_council_",
        "_wfz_cash_mentor_council_",
        "cash_office_search_",
        "_wfz_cash_office_search_",
        "cash_evidence_lab_",
        "_wfz_cash_evidence_lab_",
        "cash_defense_committee_",
        "_wfz_cash_defense_committee_",
        "cash_evidence_",
        "cash_cross_check_",
        "cash_defense_",
        "historical_game_",
    )
    for key in list(st.session_state):
        if str(key).startswith(game_widget_prefixes):
            st.session_state.pop(key, None)
    st.session_state.pop("game_player_identity_input", None)
    st.session_state.pop("_wfz_cash_game_reward_step", None)
    st.session_state.pop("_wfz_cash_game_reward_next_stage", None)
    st.session_state.pop("_wfz_cash_game_selected_keepsake", None)


def _restart_cash_game(*, require_new_identity: bool) -> None:
    """Start a clean run at teaching or at the in-game identity terminal."""
    current_name = _normalise_game_player_name(
        st.session_state.get("game_player_name", "")
    ) or "待命调查员"
    _clear_cash_game_round_state()
    # A hidden bounded alias keeps a valid browser checkpoint while the
    # identity terminal is waiting for a replacement name.
    st.session_state["game_player_name"] = current_name
    st.session_state["cash_case_stage"] = "briefing"
    st.session_state["cash_defense_lives"] = 3
    if require_new_identity:
        st.session_state["cash_identity_required"] = True
    st.session_state.pop("_wfz_cash_game_overlay", None)
    st.rerun()


def _go_back_one_cash_game_step(stage: str) -> None:
    """Return to the previous playable scene without erasing the whole run."""
    if stage == "practice":
        phase = str(
            st.session_state.get("cash_dual_clock_phase", "routes")
        )
        previous_phase = {
            "door": "orders",
            "orders": "hypothesis",
            "hypothesis": "routes",
        }.get(phase)
        if previous_phase is not None:
            st.session_state["cash_dual_clock_phase"] = previous_phase
            if phase == "door":
                st.session_state.pop(
                    "cash_investigation_orders_unlocked", None
                )
            elif phase == "orders":
                st.session_state.pop("cash_gap_hypothesis_unlocked", None)
            elif phase == "hypothesis":
                st.session_state.pop("cash_clock_assignment_unlocked", None)
            st.session_state["cash_dual_clock_revision"] = (
                int(st.session_state.get("cash_dual_clock_revision", 0)) + 1
            )
            st.session_state.pop("_wfz_cash_dual_clock_feedback", None)
            st.rerun()
    if (
        stage in {"cross_check", "evidence", "evidence_completed"}
        and int(st.session_state.get("cash_evidence_lab_version", 0)) == 1
    ):
        phase = str(
            st.session_state.get("cash_evidence_lab_phase", "reading")
        )
        previous_phase = {
            "classification": ("reading", "reading"),
            "chain": ("classification", "cross_check"),
        }.get(phase)
        if previous_phase is not None:
            prior_phase, prior_stage = previous_phase
            st.session_state["cash_evidence_lab_phase"] = prior_phase
            st.session_state["cash_case_stage"] = prior_stage
            st.session_state["cash_evidence_lab_revision"] = min(
                int(
                    st.session_state.get(
                        "cash_evidence_lab_revision", 0
                    )
                )
                + 1,
                1_000_000,
            )
            st.session_state.pop(
                "_wfz_cash_evidence_lab_evaluation", None
            )
            st.session_state.pop("_wfz_cash_evidence_lab_feedback", None)
            st.session_state.pop("_wfz_cash_game_overlay", None)
            st.rerun()
    if (
        stage == "defense"
        and int(
            st.session_state.get("cash_defense_committee_version", 0)
        )
        == 1
    ):
        # Stage 8 owns a separate committee checkpoint.  Returning to the
        # evidence chain is a read-only review path: preserve passed rounds,
        # lives and the current challenge, then let a fresh chain submission
        # re-enter the same committee state without reinitialising it.
        st.session_state["cash_evidence_lab_phase"] = "chain"
        st.session_state["cash_case_stage"] = "evidence"
        st.session_state["cash_evidence_lab_review_from_defense"] = True
        st.session_state["cash_evidence_lab_revision"] = min(
            int(st.session_state.get("cash_evidence_lab_revision", 0)) + 1,
            1_000_000,
        )
        st.session_state.pop("_wfz_cash_evidence_lab_evaluation", None)
        st.session_state.pop("_wfz_cash_evidence_lab_feedback", None)
        st.session_state.pop("_wfz_cash_game_overlay", None)
        st.rerun()
    if stage == "briefing":
        st.session_state["cash_identity_required"] = True
        st.session_state.pop("_wfz_cash_game_overlay", None)
        st.session_state.pop("_wfz_cash_game_reward_step", None)
        st.session_state.pop("_wfz_cash_game_reward_next_stage", None)
        st.rerun()
    if stage == "defense_failed":
        st.session_state["cash_evidence_attempt_index"] = (
            int(st.session_state.get("cash_evidence_attempt_index", 0)) + 1
        )
        st.session_state["cash_discovered_document_ids"] = []
        st.session_state.pop("cash_evidence_explanation", None)
        st.session_state.pop("cash_cross_check_explanation", None)
        st.session_state.pop("cash_defense_feedback", None)
        _advance_game("investigation")
    previous_stage = _CASH_GAME_BACK_STAGES.get(stage)
    if previous_stage is None:
        st.session_state["cash_identity_required"] = True
        st.rerun()
    st.session_state.pop("_wfz_cash_game_overlay", None)
    _advance_game(previous_stage)


def _browser_research_snapshot() -> dict[str, object]:
    """Return the small device-local state last received from the browser."""
    return normalise_browser_research_state(
        st.session_state.get("_wfz_browser_research_snapshot")
    )


def _cash_game_progress_payload(
    snapshot: Mapping[str, object] | None,
) -> dict[str, object] | None:
    """Return durable content without its stale-tab conflict counter."""
    if snapshot is None:
        return None
    return {
        key: value
        for key, value in snapshot.items()
        if key != "cash_game_progress_revision"
    }


def _queue_browser_research_command(
    action: str,
    company: CompanyIdentity,
    **payload: object,
) -> None:
    """Queue one idempotent browser-storage update for the next rerun."""
    command: dict[str, object] = {
        "id": f"{action}:{company['canonical_code']}:{time_ns()}",
        "action": action,
        "company": dict(company),
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    command.update(payload)
    st.session_state["_wfz_browser_research_command"] = command


def _sync_browser_research_state() -> None:
    """Synchronise bounded research history with this visitor's browser."""
    known_snapshot = _browser_research_snapshot()
    command = st.session_state.get("_wfz_browser_research_command")
    result = _BROWSER_RESEARCH_STORAGE(
        data={
            "storage_key": "wfz.research.v1",
            "max_recent": MAX_RECENT_RESEARCH,
            "max_watchlist": MAX_LOCAL_WATCHLIST,
            "max_evidence_checkpoints": MAX_EVIDENCE_CHECKPOINTS,
            "max_research_theses": MAX_RESEARCH_THESES,
            "known_snapshot": known_snapshot,
            "command": command,
        },
        default={"snapshot": known_snapshot},
        key="wfz_browser_research_storage",
        on_snapshot_change=lambda: None,
    )

    raw_snapshot = getattr(result, "snapshot", None)
    if raw_snapshot is None and isinstance(result, Mapping):
        raw_snapshot = result.get("snapshot")
    snapshot = normalise_browser_research_state(raw_snapshot)
    st.session_state["_wfz_browser_research_snapshot"] = snapshot

    if isinstance(command, Mapping) and (
        snapshot.get("last_command_id") == command.get("id")
    ):
        st.session_state.pop("_wfz_browser_research_command", None)


def _validated_research_case_store(
    value: object,
) -> dict[str, object] | None:
    """Return a valid v1 store without repairing or dropping case data."""
    try:
        validate_research_case_store(value)
    except (
        ResearchCaseCapacityError,
        ResearchCaseValidationError,
        TypeError,
        ValueError,
    ):
        return None
    return dict(value)  # type: ignore[arg-type]


def _research_case_store_snapshot() -> dict[str, object]:
    """Return the current bounded case store held by this Streamlit session."""
    stored = _validated_research_case_store(
        st.session_state.get(RESEARCH_CASE_STORE_SESSION_KEY)
    )
    if stored is not None:
        return stored
    fresh = empty_research_case_store()
    st.session_state[RESEARCH_CASE_STORE_SESSION_KEY] = fresh
    return fresh


def _stage_research_case_store(
    store: Mapping[str, object],
    *,
    base_store_revision: int,
) -> None:
    """Stage one validated snapshot for an explicit browser write."""
    validate_research_case_store(store)
    snapshot = dict(store)
    st.session_state[RESEARCH_CASE_STORE_SESSION_KEY] = snapshot
    st.session_state[RESEARCH_CASE_PENDING_SESSION_KEY] = snapshot
    st.session_state[RESEARCH_CASE_PENDING_BASE_KEY] = base_store_revision


def _reduce_research_case_command(
    store: Mapping[str, object],
    action: str,
    **payload: object,
) -> dict[str, object]:
    """Build and apply one revision-checked local case-store command."""
    emitted_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    command = {
        "command_id": f"{action}:{uuid4().hex}",
        "base_store_revision": int(store["store_revision"]),
        "action": action,
        "emitted_at": emitted_at,
        **payload,
    }
    return reduce_research_case_store(store, command)


def _utc_today() -> date:
    """Return the calendar date used by UTC-stamped case mutations.

    Case bridges validate dates against their UTC ``emitted_at`` timestamp.
    Using the Mac/server local date here could otherwise reject a legitimate
    run during the British-summer-time hour after local midnight.
    """
    return datetime.now(timezone.utc).date()


def _roll_forward_current_research_case(
    store: Mapping[str, object],
    case: Mapping[str, object],
) -> tuple[dict[str, object], Mapping[str, object]]:
    """Advance a reused current case before adding newly observed evidence."""
    if case.get("scope", {}).get("mode") != "current":
        return dict(store), case
    effective_date = str(
        case.get("scope", {}).get("effective_market_date", "")
    )
    today = _utc_today().isoformat()
    if not effective_date or effective_date >= today:
        return dict(store), case
    rolled = _reduce_research_case_command(
        store,
        "roll_forward",
        case_id=case["case_id"],
        effective_market_date=today,
    )
    rolled_case = rolled["cases"][case["case_id"]]
    return rolled, rolled_case


def _research_case_company_payload(
    company: CompanyIdentity,
) -> dict[str, str]:
    """Keep case identity minimal and compatible with the pure contract."""
    return {
        "code": company["code"],
        "canonical_code": company["canonical_code"],
        "name": company["name"],
        "exchange": company["exchange"],
        "exchange_name": company["exchange_name"],
    }


def _active_research_case(
    store: Mapping[str, object] | None = None,
) -> Mapping[str, object] | None:
    """Return the active, non-archived case when the reference is valid."""
    snapshot = store or _research_case_store_snapshot()
    case_id = snapshot.get("active_case_id")
    cases = snapshot.get("cases")
    if not isinstance(case_id, str) or not isinstance(cases, Mapping):
        return None
    case = cases.get(case_id)
    if not isinstance(case, Mapping) or case.get("lifecycle") != "active":
        return None
    return case


def _ensure_company_research_case(
    store: Mapping[str, object],
    company: CompanyIdentity,
) -> tuple[dict[str, object], Mapping[str, object]]:
    """Reuse or explicitly create one current case for the selected company."""
    active = _active_research_case(store)
    canonical_code = company["canonical_code"]
    if (
        active is not None
        and active.get("company", {}).get("canonical_code") == canonical_code
        and active.get("scope", {}).get("mode") == "current"
    ):
        return _roll_forward_current_research_case(store, active)

    cases = store.get("cases")
    if isinstance(cases, Mapping):
        candidates = [
            case
            for case in cases.values()
            if isinstance(case, Mapping)
            and case.get("lifecycle") == "active"
            and case.get("company", {}).get("canonical_code") == canonical_code
            and case.get("scope", {}).get("mode") == "current"
        ]
        if candidates:
            chosen = max(
                candidates,
                key=lambda item: str(item.get("updated_at", "")),
            )
            activated = _reduce_research_case_command(
                store,
                "activate",
                case_id=chosen["case_id"],
            )
            activated_case = _active_research_case(activated) or chosen
            return _roll_forward_current_research_case(
                activated,
                activated_case,
            )

    case_id = f"case:{company['canonical_code']}:{uuid4().hex[:12]}"
    created = _reduce_research_case_command(
        store,
        "create",
        case_id=case_id,
        company=_research_case_company_payload(company),
        mode="current",
        as_of_date=None,
        effective_market_date=_utc_today().isoformat(),
    )
    case = _active_research_case(created)
    if case is None:  # Defensive: the reducer must activate a new case.
        raise ResearchCaseValidationError("新研究案件没有被正确激活。")
    return created, case


def _sync_research_case_store() -> None:
    """Synchronise the independent bounded case store on research pages only."""
    current = _research_case_store_snapshot()
    pending = _validated_research_case_store(
        st.session_state.get(RESEARCH_CASE_PENDING_SESSION_KEY)
    )
    hydrated = bool(st.session_state.get(RESEARCH_CASE_HYDRATED_KEY, False))
    known_snapshot = pending or current
    writer_id = str(st.session_state.get("_wfz_research_case_writer_id", ""))
    if len(writer_id) != 32:
        writer_id = uuid4().hex
        st.session_state["_wfz_research_case_writer_id"] = writer_id
    known_status = str(
        st.session_state.get(RESEARCH_CASE_STORAGE_STATUS_KEY, "pending")
    )
    base_revision = int(
        st.session_state.get(
            RESEARCH_CASE_PENDING_BASE_KEY,
            current.get("store_revision", 0),
        )
    )
    try:
        result = _RESEARCH_CASE_STORAGE(
            data={
                "storage_key": RESEARCH_CASE_STORE_KEY,
                "max_store_bytes": RESEARCH_CASE_MAX_STORE_BYTES,
                "known_snapshot": known_snapshot,
                "known_storage_status": known_status,
                "write_enabled": hydrated and pending is not None,
                "writer_id": writer_id,
                "base_revision": base_revision,
            },
            default={
                # A page switch can recreate the component before it has a
                # browser result. Keep the last acknowledged storage status:
                # unchanged localStorage deliberately sends no redundant event.
                # A default is never a browser acknowledgement of a pending
                # write, so do not echo known_snapshot back as a saved value.
                "snapshot": None,
                "storage_status": known_status if hydrated else "pending",
            },
            key="wfz_research_case_storage",
            on_snapshot_change=lambda: None,
            on_storage_status_change=lambda: None,
        )
    except (ValueError, st.errors.StreamlitAPIException) as error:
        if "is not registered" not in str(error):
            raise
        st.session_state[RESEARCH_CASE_HYDRATED_KEY] = True
        st.session_state[RESEARCH_CASE_STORAGE_STATUS_KEY] = "unavailable"
        return

    raw_snapshot = getattr(result, "snapshot", None)
    raw_status = getattr(result, "storage_status", None)
    if isinstance(result, Mapping):
        raw_snapshot = result.get("snapshot", raw_snapshot)
        raw_status = result.get("storage_status", raw_status)
    if raw_status == "pending":
        # JavaScript only returns a completed read status. A pending default
        # (including a stale one from a remount) is not new browser evidence.
        return
    if raw_status in {"available", "unavailable", "invalid"}:
        st.session_state[RESEARCH_CASE_STORAGE_STATUS_KEY] = raw_status

    browser_snapshot = _validated_research_case_store(raw_snapshot)
    if (
        raw_status == "available"
        and raw_snapshot is not None
        and browser_snapshot is None
    ):
        # The browser component performs only a cheap structural pre-check.
        # Python owns the canonical deep contract.  Fail closed when an
        # apparently available localStorage value does not satisfy it: never
        # replace the current in-memory case or enable writes over the invalid
        # browser payload.
        st.session_state[RESEARCH_CASE_STORAGE_STATUS_KEY] = "invalid"
        st.session_state[RESEARCH_CASE_HYDRATED_KEY] = True
        return
    if not hydrated and raw_status in {"available", "unavailable", "invalid"}:
        if browser_snapshot is not None:
            st.session_state[RESEARCH_CASE_STORE_SESSION_KEY] = browser_snapshot
        st.session_state[RESEARCH_CASE_HYDRATED_KEY] = True
        return

    if not hydrated:
        return

    if pending is not None:
        if raw_status == "unavailable":
            # Preserve the user's work for this live session while making the
            # lack of durable browser storage explicit in the interface.
            st.session_state[RESEARCH_CASE_STORE_SESSION_KEY] = pending
            st.session_state.pop(RESEARCH_CASE_PENDING_SESSION_KEY, None)
            st.session_state.pop(RESEARCH_CASE_PENDING_BASE_KEY, None)
        elif browser_snapshot == pending:
            st.session_state[RESEARCH_CASE_STORE_SESSION_KEY] = pending
            st.session_state.pop(RESEARCH_CASE_PENDING_SESSION_KEY, None)
            st.session_state.pop(RESEARCH_CASE_PENDING_BASE_KEY, None)
        elif (
            browser_snapshot is not None
            and int(browser_snapshot["store_revision"])
            >= int(pending["store_revision"])
        ):
            st.session_state[RESEARCH_CASE_STORE_SESSION_KEY] = browser_snapshot
            st.session_state.pop(RESEARCH_CASE_PENDING_SESSION_KEY, None)
            st.session_state.pop(RESEARCH_CASE_PENDING_BASE_KEY, None)
            st.session_state["_wfz_research_case_conflict"] = (
                "另一浏览器标签页更新了研究案件；已保留较新的版本。"
            )
    elif browser_snapshot is not None and int(
        browser_snapshot["store_revision"]
    ) > int(current["store_revision"]):
        st.session_state[RESEARCH_CASE_STORE_SESSION_KEY] = browser_snapshot


def _sync_cash_game_progress() -> None:
    """Restore, then continuously save, this device's game checkpoint."""
    session_schema_version = st.session_state.get(
        "_wfz_cash_game_schema_version"
    )
    if session_schema_version != CASH_GAME_PROGRESS_VERSION:
        # A running Streamlit session can survive a code refresh briefly. Do
        # not let that older in-memory identity bypass the redesigned prologue.
        clear_cash_game_progress_state(st.session_state)
        for key in (
            "_wfz_cash_game_last_synced_snapshot",
            "_wfz_cash_game_pending_snapshot",
            "_wfz_cash_game_progress_hydrated",
            "_wfz_cash_game_restored",
        ):
            st.session_state.pop(key, None)
        st.session_state["_wfz_cash_game_schema_version"] = (
            CASH_GAME_PROGRESS_VERSION
        )
    writer_id = str(
        st.session_state.get("_wfz_cash_game_writer_id", "")
    )
    if len(writer_id) != 32:
        writer_id = uuid4().hex
        st.session_state["_wfz_cash_game_writer_id"] = writer_id
    known_snapshot = build_cash_game_progress_snapshot(st.session_state)
    hydrated = bool(
        st.session_state.get("_wfz_cash_game_progress_hydrated", False)
    )
    last_synced_snapshot = normalise_cash_game_progress_snapshot(
        st.session_state.get("_wfz_cash_game_last_synced_snapshot")
    )
    pending_snapshot = normalise_cash_game_progress_snapshot(
        st.session_state.get("_wfz_cash_game_pending_snapshot")
    )
    if hydrated and known_snapshot is not None:
        reference_snapshot = pending_snapshot or last_synced_snapshot
        if reference_snapshot is None:
            pending_snapshot = known_snapshot
            st.session_state[
                "_wfz_cash_game_pending_snapshot"
            ] = pending_snapshot
        elif (
            _cash_game_progress_payload(known_snapshot)
            != _cash_game_progress_payload(reference_snapshot)
        ):
            current_revision = int(
                known_snapshot.get("cash_game_progress_revision", 0)
            )
            reference_revision = int(
                reference_snapshot.get("cash_game_progress_revision", 0)
            )
            st.session_state["cash_game_progress_revision"] = min(
                max(current_revision, reference_revision) + 1,
                9_000_000_000_000_000,
            )
            known_snapshot = build_cash_game_progress_snapshot(
                st.session_state
            )
            pending_snapshot = known_snapshot
            st.session_state[
                "_wfz_cash_game_pending_snapshot"
            ] = pending_snapshot
        else:
            # Keep the pending revision stable while the browser component
            # acknowledges the write; repeated Streamlit reruns must not turn
            # one user action into multiple revisions.
            reference_revision = int(
                reference_snapshot.get("cash_game_progress_revision", 0)
            )
            if int(
                known_snapshot.get("cash_game_progress_revision", 0)
            ) != reference_revision:
                st.session_state["cash_game_progress_revision"] = (
                    reference_revision
                )
                known_snapshot = build_cash_game_progress_snapshot(
                    st.session_state
                )
    known_status = str(
        st.session_state.get("_wfz_cash_game_storage_status", "pending")
    )
    try:
        result = _CASH_GAME_PROGRESS_STORAGE(
            data={
                "storage_key": "wfz.cash-game.v2",
                "known_snapshot": known_snapshot,
                "known_storage_status": known_status,
                "write_enabled": hydrated,
                "writer_id": writer_id,
                "base_revision": int(
                    (last_synced_snapshot or {}).get(
                        "cash_game_progress_revision",
                        0,
                    )
                ),
            },
            default={
                "snapshot": known_snapshot,
                "storage_status": "pending",
            },
            key="wfz_cash_game_progress_storage",
            on_snapshot_change=lambda: None,
            on_storage_status_change=lambda: None,
        )
    except (ValueError, st.errors.StreamlitAPIException) as error:
        if "is not registered" not in str(error):
            raise
        # Streamlit's isolated page tester can reset the component registry.
        # Keep the same in-memory state rather than making tests depend on a
        # browser implementation detail.
        st.session_state["_wfz_cash_game_progress_hydrated"] = True
        st.session_state["_wfz_cash_game_storage_status"] = "unavailable"
        return

    raw_snapshot = getattr(result, "snapshot", None)
    raw_status = getattr(result, "storage_status", None)
    if isinstance(result, Mapping):
        raw_snapshot = result.get("snapshot", raw_snapshot)
        raw_status = result.get("storage_status", raw_status)

    if raw_status in {"pending", "available", "unavailable"}:
        st.session_state["_wfz_cash_game_storage_status"] = raw_status

    # Never regard the component's Python default as a successful browser
    # read.  Waiting for an explicit available/unavailable state prevents a
    # fresh server session from overwriting a valid local checkpoint.
    if not hydrated and raw_status in {"available", "unavailable"}:
        snapshot = normalise_cash_game_progress_snapshot(raw_snapshot)
        if snapshot is not None:
            restore_cash_game_progress_snapshot(st.session_state, snapshot)
            st.session_state["_wfz_cash_game_restored"] = True
            st.session_state["_wfz_cash_game_last_synced_snapshot"] = snapshot
            st.session_state.pop("_wfz_cash_game_pending_snapshot", None)
        st.session_state["_wfz_cash_game_progress_hydrated"] = True

    # A newer checkpoint from another tab always wins. Restore it instead of
    # allowing this older tab to roll the device back on its next interaction.
    if hydrated:
        browser_snapshot = normalise_cash_game_progress_snapshot(raw_snapshot)
        current_snapshot = build_cash_game_progress_snapshot(st.session_state)
        base_revision = int(
            (last_synced_snapshot or {}).get(
                "cash_game_progress_revision",
                0,
            )
        )
        if browser_cash_game_snapshot_wins(
            current_snapshot,
            browser_snapshot,
            base_revision=base_revision,
        ):
            restore_cash_game_progress_snapshot(
                st.session_state,
                browser_snapshot,
            )
            st.session_state["_wfz_cash_game_restored"] = True
            st.session_state[
                "_wfz_cash_game_last_synced_snapshot"
            ] = browser_snapshot
            st.session_state.pop("_wfz_cash_game_pending_snapshot", None)
        elif (
            current_snapshot is not None
            and (
                raw_status == "unavailable"
                or (
                    raw_status == "available"
                    and browser_snapshot == current_snapshot
                )
            )
        ):
            # Only an exact browser echo acknowledges a durable write.  A
            # component default or an older value must not advance the base
            # revision used for stale-tab protection.
            st.session_state[
                "_wfz_cash_game_last_synced_snapshot"
            ] = current_snapshot
            st.session_state.pop("_wfz_cash_game_pending_snapshot", None)


def _request_user_agent() -> str:
    """Return a user-agent when available without coupling tests to context."""
    try:
        headers = st.context.headers
        return str(headers.get("User-Agent", headers.get("user-agent", "")))
    except (AttributeError, RuntimeError):
        return ""


def _sync_device_experience() -> None:
    """Synchronise a bounded manual layout preference with this browser."""
    fallback_detected = infer_device_from_user_agent(_request_user_agent())
    known_preference = normalise_device_preference(
        st.session_state.get("_wfz_device_preference", "auto")
    )
    known_detected = str(
        st.session_state.get("_wfz_detected_device_mode", fallback_detected)
    )
    if known_detected not in {"mobile", "desktop"}:
        known_detected = fallback_detected
    known_state = {
        "preference": known_preference,
        "detected": known_detected,
        "effective": effective_device_mode(
            known_preference,
            known_detected,
        ),
        "storage_status": str(
            st.session_state.get("_wfz_device_storage_status", "pending")
        ),
    }
    command = st.session_state.get("_wfz_device_preference_command")
    try:
        result = _DEVICE_EXPERIENCE_STORAGE(
            data={
                "storage_key": "wfz.device-layout.v1",
                "known_state": known_state,
                "preference_command": command,
            },
            default={"state": known_state},
            key="wfz_device_experience_storage",
            on_state_change=lambda: None,
        )
    except (ValueError, st.errors.StreamlitAPIException) as error:
        if "is not registered" not in str(error):
            raise
        result = {"state": known_state}

    raw_state = getattr(result, "state", None)
    if isinstance(result, Mapping):
        raw_state = result.get("state", raw_state)
    if not isinstance(raw_state, Mapping):
        raw_state = known_state

    preference = normalise_device_preference(
        raw_state.get("preference", known_preference)
    )
    detected = str(raw_state.get("detected", known_detected))
    if detected not in {"mobile", "desktop"}:
        detected = known_detected
    effective = effective_device_mode(preference, detected)
    storage_status = str(raw_state.get("storage_status", "pending"))
    if storage_status not in {"pending", "available", "unavailable"}:
        storage_status = "pending"

    st.session_state["_wfz_device_preference"] = preference
    st.session_state["_wfz_detected_device_mode"] = detected
    st.session_state["_wfz_effective_device_mode"] = effective
    st.session_state["_wfz_device_storage_status"] = storage_status
    if command == preference:
        st.session_state.pop("_wfz_device_preference_command", None)


def _queue_device_preference() -> None:
    """Queue the device selector's manual choice before Streamlit reruns."""
    chosen_label = st.session_state.get("_wfz_device_selector")
    reverse_labels = {label: key for key, label in DEVICE_LABELS.items()}
    preference = reverse_labels.get(str(chosen_label), "auto")
    st.session_state["_wfz_device_preference"] = preference
    st.session_state["_wfz_device_preference_command"] = preference
    detected = st.session_state.get("_wfz_detected_device_mode", "desktop")
    st.session_state["_wfz_effective_device_mode"] = effective_device_mode(
        preference,
        detected,
    )


def _render_device_experience_sidebar() -> None:
    """Offer a persistent fallback when automatic responsive layout is wrong."""
    preference = normalise_device_preference(
        st.session_state.get("_wfz_device_preference", "auto")
    )
    preferred_label = DEVICE_LABELS[preference]
    if st.session_state.get("_wfz_device_selector") != preferred_label:
        st.session_state["_wfz_device_selector"] = preferred_label

    with st.sidebar.expander("选择浏览设备", expanded=False):
        st.caption(
            "已根据当前设备为你匹配布局"
            if preference == "auto"
            else "当前采用你手动选择的布局"
        )
        st.radio(
            "设备布局",
            options=list(DEVICE_LABELS.values()),
            key="_wfz_device_selector",
            on_change=_queue_device_preference,
            horizontal=True,
            label_visibility="collapsed",
        )
        st.caption(
            "系统会自动识别设备；如果页面比例不合适，也可以手动切换。"
            "选择正确的设备布局，图表、线索和操作区域会更清晰。"
        )
        if preference != "auto":
            st.caption(
                "当前使用：手机布局"
                if preference == "mobile"
                else "当前使用：电脑布局"
            )


def _queue_honour_alias_update(player_name: str) -> None:
    """Keep an existing device-local honour record aligned after a rename."""
    normalised_name = _normalise_game_player_name(player_name)
    record = normalise_honour_record(
        st.session_state.get("_wfz_honour_archive_record")
    )
    if not normalised_name or record is None:
        return
    updated_record = {**record, "player_name": normalised_name}
    st.session_state["_wfz_honour_archive_record"] = updated_record
    st.session_state["_wfz_honour_alias_command"] = normalised_name


def _sync_honour_archive_record(
    player_name: str,
    *,
    completed: bool,
) -> HonourRecord | None:
    """Load a browser record, creating it only after true completion."""
    known_record = normalise_honour_record(
        st.session_state.get("_wfz_honour_archive_record")
    )
    if known_record is None and completed:
        # Keep the fallback stable while the browser component reads storage.
        known_record = build_honour_record(player_name)
        st.session_state["_wfz_honour_archive_record"] = known_record

    known_status = str(
        st.session_state.get("_wfz_honour_storage_status", "pending")
    )
    rename_to = _normalise_game_player_name(
        st.session_state.get("_wfz_honour_alias_command", "")
    )
    try:
        result = _HONOUR_ARCHIVE_STORAGE(
            data={
                "storage_key": "wfz.honour.v2",
                "mission_id": FIRST_CASE_MISSION_ID,
                "case_title": FIRST_CASE_TITLE,
                "player_name": player_name,
                "completed": completed,
                "rename_to": rename_to or None,
                "known_record": known_record,
                "known_storage_status": known_status,
            },
            default={
                "record": known_record,
                "storage_status": known_status,
            },
            key="wfz_honour_archive_storage",
            on_record_change=lambda: None,
            on_storage_status_change=lambda: None,
        )
    except (ValueError, st.errors.StreamlitAPIException) as error:
        # Streamlit's isolated page tester can clear the component registry
        # between runs. Production browser/storage failures still surface via
        # the component's explicit unavailable status.
        if "is not registered" not in str(error):
            raise
        return known_record
    raw_record = getattr(result, "record", None)
    raw_status = getattr(result, "storage_status", None)
    if isinstance(result, Mapping):
        raw_record = raw_record or result.get("record")
        raw_status = raw_status or result.get("storage_status")
    record = normalise_honour_record(raw_record) or known_record
    if record is not None:
        st.session_state["_wfz_honour_archive_record"] = record
        if rename_to and record["player_name"] == rename_to:
            st.session_state.pop("_wfz_honour_alias_command", None)
    if raw_status in {"pending", "available", "unavailable"}:
        st.session_state["_wfz_honour_storage_status"] = raw_status
    return record


def _store_selected_company(company: CompanyIdentity) -> None:
    """Keep one company identity across every research subpage."""
    st.session_state["selected_company"] = dict(company)
    _queue_browser_research_command("record_research", company)


def _selected_company() -> CompanyIdentity | None:
    """Return the selected company if its stored shape is still valid."""
    stored = st.session_state.get("selected_company")
    if not isinstance(stored, dict):
        return None
    required = {
        "code",
        "name",
        "exchange",
        "exchange_name",
        "canonical_code",
    }
    if not required.issubset(stored):
        return None
    return stored  # type: ignore[return-value]


def _build_radar_research_context(
    row: ResearchQueueRow,
    *,
    scanned_on: date | None = None,
) -> dict[str, object]:
    """Keep only the evidence needed to explain why research was opened."""
    latest_disclosure = row["latest_disclosure"]
    return {
        "canonical_code": row["company"]["canonical_code"],
        "scan_date": (scanned_on or date.today()).isoformat(),
        "market_date": row["latest_date"],
        "research_priority": row["research_priority"],
        "radar_status": row["radar_status"],
        "triggered_signals": list(row["triggered_signals"]),
        "research_reasons": list(row["research_reasons"]),
        "disclosure_status": row["disclosure_status"],
        "latest_disclosure": (
            dict(latest_disclosure)
            if latest_disclosure is not None
            else None
        ),
    }


def _matching_radar_research_context(
    company: CompanyIdentity,
) -> Mapping[str, object] | None:
    """Return radar context only when it belongs to the selected company."""
    context = st.session_state.get(RADAR_RESEARCH_CONTEXT_KEY)
    if not isinstance(context, Mapping):
        return None
    if context.get("canonical_code") != company["canonical_code"]:
        return None
    return context


def _handoff_market_radar_to_comprehensive(
    row: ResearchQueueRow,
) -> None:
    """Carry one radar clue into a fresh, user-triggered comprehensive run."""
    company = row["company"]
    _store_selected_company(company)
    st.session_state[RADAR_RESEARCH_CONTEXT_KEY] = (
        _build_radar_research_context(row)
    )
    # A prior brief may describe an older run.  Clear only the rendered result;
    # the one-hour source cache can still make the next explicit run fast.
    st.session_state.pop(COMPREHENSIVE_BRIEF_KEY, None)
    st.session_state.pop(COMPREHENSIVE_ELAPSED_KEY, None)
    _switch_page("comprehensive")


def _show_radar_research_context(company: CompanyIdentity) -> None:
    """Explain the radar clue without presenting it as a conclusion."""
    context = _matching_radar_research_context(company)
    if context is None:
        return

    triggered_signals = context.get("triggered_signals", [])
    signal_text = (
        "、".join(str(item) for item in triggered_signals)
        if isinstance(triggered_signals, list) and triggered_signals
        else "未触发三项门槛"
    )
    research_reasons = context.get("research_reasons", [])
    reason_text = (
        "；".join(str(item) for item in research_reasons)
        if isinstance(research_reasons, list) and research_reasons
        else "等待综合研究重新核验"
    )

    with st.container(border=True):
        st.markdown("#### 🛰️ 本次研究由自选股雷达触发")
        summary_columns = st.columns(3)
        summary_columns[0].metric(
            "研究顺序",
            str(context.get("research_priority", "待核验")),
        )
        summary_columns[1].metric(
            "雷达状态",
            str(context.get("radar_status", "待核验")),
        )
        summary_columns[2].metric(
            "行情日期",
            str(context.get("market_date", "待核验")),
        )
        st.write(f"**雷达触发证据：** {signal_text}")
        st.write(f"**进入深度研究的原因：** {reason_text}。")

        latest_disclosure = context.get("latest_disclosure")
        if isinstance(latest_disclosure, Mapping):
            st.write(
                "**雷达已找到的最近官方公告：** "
                + str(latest_disclosure.get("title", "标题待核验"))
            )
            st.caption(
                f"{latest_disclosure.get('published_date', '日期待核验')}｜"
                f"{latest_disclosure.get('category', '类别待核验')}｜"
                f"关注程度：{latest_disclosure.get('attention', '待核验')}｜"
                f"{context.get('disclosure_status', '状态待核验')}｜"
                "综合研究仍会重新读取官方来源。"
            )
        else:
            st.caption(
                f"官方公告：{context.get('disclosure_status', '待核验')}。"
                "综合研究会再次尝试官方来源。"
            )

        st.caption(
            f"雷达扫描日：{context.get('scan_date', '待核验')}。"
            "以上内容只是本次研究的入口线索，不是投资结论；"
            "点击下方按钮后，综合 Agent 才会独立核验五条证据链。"
        )


def _render_company_search(
    *,
    key_prefix: str,
    navigate_on_success: bool,
    navigate_target: str = "company",
    auto_run_comprehensive: bool = False,
    submit_disabled: bool = False,
) -> CompanyIdentity | None:
    """Resolve a company code/name with a live directory and safe fallback."""
    matches_key = f"{key_prefix}_company_matches"
    with st.form(f"{key_prefix}_company_search_form"):
        query = st.text_input(
            "输入A股公司名称或6位股票代码",
            placeholder="例如：贵州茅台、600519、宁德时代、300750",
            key=f"{key_prefix}_company_query",
        )
        submitted = st.form_submit_button(
            "开始研究",
            type="primary",
            width="stretch",
            disabled=submit_disabled,
        )

    if submitted:
        # A valid six-digit code and the small verified demonstration list can
        # be resolved locally.  Do not make every user wait for the full live
        # A-share directory when it cannot improve that result.
        matches = resolve_company(query, None)
        if not matches and str(query).strip():
            directory: pd.DataFrame | None
            try:
                with st.spinner("正在核验上市公司身份……"):
                    directory = load_a_share_directory()
            except (DataSourceError, ValueError):
                directory = None
                st.info(
                    "实时公司目录暂时不可用，系统正在使用本地核验名单；"
                    "直接输入6位股票代码仍可继续。"
                )
            matches = resolve_company(query, directory)
        st.session_state[matches_key] = matches
        if not matches:
            st.warning(
                "暂时没有找到匹配的沪、深或北交所上市公司。"
                "请检查名称，或直接输入6位股票代码。"
            )
            return None

        if len(matches) == 1:
            company = matches[0]
            _store_selected_company(company)
            if auto_run_comprehensive:
                _execute_comprehensive_research(company)
            if navigate_on_success:
                _switch_page(navigate_target)
            return company

    matches = st.session_state.get(matches_key, [])
    if isinstance(matches, list) and len(matches) > 1:
        options = {
            (
                f"{item['name']}｜{item['canonical_code']}｜"
                f"{item['exchange_name']}"
            ): item
            for item in matches
        }
        selection = st.selectbox(
            "找到多个结果，请确认研究对象",
            options=list(options),
            key=f"{key_prefix}_company_choice",
        )
        if st.button(
            "确认公司",
            type="primary",
            width="stretch",
            key=f"{key_prefix}_confirm_company",
        ):
            company = options[selection]
            _store_selected_company(company)
            if auto_run_comprehensive:
                _execute_comprehensive_research(company)
            if navigate_on_success:
                _switch_page(navigate_target)
            return company
    return _selected_company()


def _show_company_banner(company: CompanyIdentity) -> None:
    """Keep company, code, exchange, and research scope visible."""
    st.info(
        f"当前研究对象：**{company['name']}**｜"
        f"**{company['canonical_code']}**｜"
        f"{company['exchange_name']}。"
    )
    if company["name"] == "待核验公司":
        st.warning(
            "当前只根据6位代码识别了交易所，公司名称尚未通过实时目录核验。"
            "请在数据源恢复后重新搜索，核验前不要据此形成结论。"
        )

    snapshot = _browser_research_snapshot()
    watchlist_codes = {
        item["canonical_code"]
        for item in snapshot["watchlist"]
        if isinstance(item, Mapping) and "canonical_code" in item
    }
    is_saved = company["canonical_code"] in watchlist_codes
    action_columns = st.columns(2)
    if action_columns[0].button(
        "★ 已加入本机自选股（点击移除）"
        if is_saved
        else "☆ 加入本机自选股",
        key=f"toggle_local_watchlist_{company['canonical_code']}",
        width="stretch",
    ):
        _queue_browser_research_command("toggle_watchlist", company)
        st.rerun()
    if action_columns[1].button(
        "更换研究公司",
        key=f"change_company_{company['canonical_code']}",
        width="stretch",
    ):
        st.session_state.pop("selected_company", None)
        _switch_page("research_terminal")


def _render_local_research_hub() -> None:
    """Show device-local recent research and a five-company watchlist."""
    snapshot = _browser_research_snapshot()
    recent = snapshot["recent"]
    watchlist = snapshot["watchlist"]
    watchlist_codes = {
        item["canonical_code"]
        for item in watchlist
        if isinstance(item, Mapping) and "canonical_code" in item
    }

    st.markdown(
        '<div class="wfz-section-label">'
        "我的研究入口 · STORED ON THIS DEVICE"
        "</div>",
        unsafe_allow_html=True,
    )
    recent_column, watchlist_column = st.columns(2)
    with recent_column:
        st.subheader("最近研究")
        if not recent:
            st.caption("研究过的公司会自动出现在这里，最多保留6家。")
        for item in recent:
            if not isinstance(item, Mapping):
                continue
            canonical_code = str(item["canonical_code"])
            company = dict(item)
            row_columns = st.columns([3, 2])
            if row_columns[0].button(
                f"继续研究｜{item['name']} · {item['code']}",
                width="stretch",
                key=f"recent_open_{canonical_code}",
            ):
                _store_selected_company(company)  # type: ignore[arg-type]
                _switch_page("comprehensive")
            is_saved = canonical_code in watchlist_codes
            if row_columns[1].button(
                "★ 移出自选" if is_saved else "☆ 加入自选",
                width="stretch",
                key=f"recent_watchlist_{canonical_code}",
            ):
                _queue_browser_research_command(
                    "toggle_watchlist",
                    company,  # type: ignore[arg-type]
                )
                st.rerun()

    with watchlist_column:
        st.subheader(f"我的自选股｜{len(watchlist)}/{MAX_LOCAL_WATCHLIST}")
        if not watchlist:
            st.caption("可从最近研究或公司页面加入，最多保存5家。")
        for item in watchlist:
            if not isinstance(item, Mapping):
                continue
            canonical_code = str(item["canonical_code"])
            company = dict(item)
            row_columns = st.columns([3, 1])
            if row_columns[0].button(
                f"研究｜{item['name']} · {item['code']}",
                width="stretch",
                key=f"watchlist_open_{canonical_code}",
            ):
                _store_selected_company(company)  # type: ignore[arg-type]
                _switch_page("comprehensive")
            if row_columns[1].button(
                "移除",
                width="stretch",
                key=f"watchlist_remove_{canonical_code}",
            ):
                _queue_browser_research_command(
                    "toggle_watchlist",
                    company,  # type: ignore[arg-type]
                )
                st.rerun()

    if snapshot["storage_status"] == "unavailable":
        st.warning(
            "当前浏览器限制了本机存储，这些记录暂时只能保留在本次访问中。"
        )
    else:
        st.caption(
            "这些记录只保存在当前浏览器，不上传姓名、联系方式、年报文件或"
            "其他个人数据；清理浏览器网站数据后记录会被删除。"
        )


def _format_percent(value: float | None) -> str:
    """Format an optional ratio without disguising missing evidence as zero."""
    return "数据不足" if value is None else f"{value:.1%}"


def _format_optional_cny_100m(value: float | None) -> str:
    """Format one optional RMB amount without turning missing data into zero."""
    return "数据不足" if value is None else f"¥{value / 100_000_000:,.2f}亿"


def _format_percentage_point_change(value: float | None) -> str | None:
    """Format a ratio difference as percentage points, not growth."""
    if value is None:
        return None
    return f"较上年 {value * 100:+.1f}个百分点"


def _format_multiple_change(value: float | None) -> str | None:
    """Format the change in a multiple without positive/negative colouring."""
    if value is None:
        return None
    return f"较上年 {value:+.2f}倍"


def _show_market_activity_evidence(
    activity: MarketActivityEvidence,
) -> None:
    """Render activity signals separately from investment interpretation."""
    st.subheader("市场活跃度证据")
    st.caption(
        "这里回答“当天交易是否活跃”，不把放量或涨停候选解释成利好、"
        "利空或买卖信号。"
    )
    columns = st.columns(4)
    columns[0].metric(
        "最新日涨跌幅",
        _format_percent(activity["daily_return"]),
    )
    volume_ratio = activity["volume_ratio_20d"]
    columns[1].metric(
        "成交量 / 前20日中位数",
        "数据不足" if volume_ratio is None else f"{volume_ratio:.2f}倍",
        activity["volume_signal"],
        delta_color="off",
    )
    columns[2].metric(
        "普通换手率",
        _format_percent(activity["turnover"]),
    )
    columns[3].metric(
        "涨停状态",
        activity["limit_up_status"],
        f"规则参考 {activity['limit_up_reference']:.0%}",
        delta_color="off",
    )
    st.caption(
        f"普通换手率：{activity['turnover_status']}。"
        f"有效换手率：{activity['effective_turnover_status']}。"
    )
    with st.expander(
        "查看成交量与换手率的历史位置",
        expanded=True,
    ):
        percentile_columns = st.columns(2)
        percentile_columns[0].metric(
            "成交量历史分位",
            _format_percent(activity["volume_percentile_250d"]),
            (
                f"比较前{activity['volume_percentile_sessions']}个有效交易日"
            ),
            delta_color="off",
        )
        percentile_columns[1].metric(
            "普通换手率历史分位",
            _format_percent(activity["turnover_percentile_250d"]),
            (
                "比较前"
                f"{activity['turnover_percentile_sessions']}个有效交易日"
            ),
            delta_color="off",
        )
        st.caption(
            "分位只使用当前交易日之前最多250个有效交易日，"
            "至少需要20个样本；50%表示接近历史样本中间位置，"
            "数值越高只代表相对更活跃，不代表未来涨跌。"
            "换手率分位仍基于普通换手率，不等同于有效换手率。"
        )
    with st.expander("查看涨停候选与有效换手率的严谨边界"):
        st.write(activity["limit_up_note"])
        st.write(
            "普通换手率使用公开行情源直接提供的字段；"
            "“有效换手率”需要可核验的时点自由流通股本作为分母。"
            "当前缺少该证据时，系统明确显示缺失，不使用普通换手率冒充。"
        )
        st.markdown(
            "规则依据（截至2026-07-30）："
            "[上交所2026年交易规则]"
            "(https://www.sse.com.cn/lawandrules/sselawsrules2025/"
            "stocks/exchange/c/c_20260424_10816482.shtml)｜"
            "[深交所主板规则说明]"
            "(https://investor.szse.cn/knowledge/qa/"
            "t20230306_599093.html)｜"
            "[北交所2026年交易规则]"
            "(https://www.bse.cn/jygl_list/200028217.html)"
        )


def _show_market_anomaly_report(
    report: MarketAnomalyReport,
) -> None:
    """Render the Agent synthesis without turning anomalies into advice."""
    st.subheader("Agent 综合结论")
    if report["status"] == "compound_anomaly":
        st.warning(f"**{report['headline']}**\n\n{report['conclusion']}")
    elif report["status"] == "single_anomaly":
        st.info(f"**{report['headline']}**\n\n{report['conclusion']}")
    elif report["status"] == "insufficient_data":
        st.warning(f"**{report['headline']}**\n\n{report['conclusion']}")
    else:
        st.info(f"**{report['headline']}**\n\n{report['conclusion']}")

    status_labels = {
        "triggered": "触发",
        "not_triggered": "未触发",
        "unavailable": "证据不足",
    }
    columns = st.columns(3)
    for column, signal in zip(
        columns,
        report["signals"],
        strict=True,
    ):
        with column:
            with st.container(border=True):
                st.markdown(f"#### {signal['name']}")
                st.markdown(
                    f"**状态：{status_labels[signal['status']]}**"
                )
                st.write(signal["evidence"])
                st.caption(signal["limitation"])

    st.info(report["next_step"])
    st.caption(
        f"数据截止：{report['as_of_date']}｜"
        f"可判断 {report['available_signal_count']}/3 项｜"
        f"触发 {report['triggered_signal_count']} 项｜"
        f"最近候选日期 {report['recent_event_count']} 个。"
    )
    st.warning(report["limitation"])


def _show_anomaly_event_research(
    events: list[MarketActivityEvent],
    company: CompanyIdentity,
    announcements: pd.DataFrame | None,
    *,
    history_events: list[MarketActivityEvent] | None = None,
    market_source: str = "公开行情适配器",
    turnover_source: str = "公开行情字段或暂未取得",
) -> None:
    """Connect one selected anomaly candidate to point-in-time evidence."""
    st.subheader("候选日期与官方证据链")
    st.caption(
        "自动扫描最近250个交易日：成交量达到此前20日中位数2倍，"
        "日涨幅达到板块规则参考阈值，或普通换手率达到此前历史"
        "90%分位时进入列表。结果只用于选择研究日期，不是买卖信号。"
    )
    if not events:
        st.info("最近扫描范围内没有发现符合当前门槛的异常交易日。")
        return

    event_options = {
        f"{event['date']}｜{event['event_type']}": event
        for event in events
    }
    selected_label = st.selectbox(
        "选择一个候选日期",
        options=list(event_options),
        key=f"anomaly_event_{company['canonical_code']}",
    )
    selected = event_options[selected_label]

    with st.container(border=True):
        st.markdown(
            f"#### {selected['date']}｜{selected['event_type']}"
        )
        columns = st.columns(4)
        columns[0].metric("当日收盘", f"¥{selected['close']:,.2f}")
        columns[1].metric(
            "日涨跌幅",
            _format_percent(selected["daily_return"]),
        )
        volume_ratio = selected["volume_ratio_20d"]
        columns[2].metric(
            "成交量 / 前20日中位数",
            "数据不足" if volume_ratio is None else f"{volume_ratio:.2f}倍",
        )
        columns[3].metric(
            "普通换手率",
            _format_percent(selected["turnover"]),
        )
        st.caption(
            f"涨跌幅口径：{selected['daily_return_basis']}｜"
            "成交量历史分位："
            f"{_format_percent(selected['volume_percentile_250d'])}｜"
            "普通换手率历史分位："
            f"{_format_percent(selected['turnover_percentile_250d'])}。"
        )

    evidence_chain: EventEvidenceChain | None = None
    if announcements is None:
        st.warning(
            "官方公告源暂时不可访问。异动数字仍可核验，"
            "但系统不会使用新闻或未经核验内容替代官方公告。"
        )
    else:
        evidence_chain = build_event_evidence_chain(
            _announcement_evidence_records(announcements),
            selected["date"],
        )
        _show_event_evidence_chain(
            evidence_chain,
            event_context=selected["event_type"],
        )

    analogs = find_historical_anomaly_analogs(
        selected,
        history_events or events,
    )
    st.markdown("#### 历史相似异动｜规则匹配")
    st.caption(
        "只比较所选日期以前的信号组合、日涨跌幅、成交量倍数和"
        "普通换手率历史分位；缺失项不会按0处理。相似度不是未来"
        "涨跌预测，也不构成投资建议。"
    )
    if not analogs:
        st.info(
            "当前扫描范围内没有具备足够可比字段的更早异动日期。"
        )
    else:
        for rank, analog in enumerate(analogs, start=1):
            with st.container(border=True):
                title_column, score_column = st.columns([3, 1])
                title_column.markdown(
                    f"**{rank}. {analog['date']}｜"
                    f"{analog['event_type']}**"
                )
                score_column.metric(
                    "规则相似度",
                    f"{analog['similarity_score']:.0%}",
                )
                volume_ratio = analog["volume_ratio_20d"]
                volume_ratio_text = (
                    "数据不足"
                    if volume_ratio is None
                    else f"{volume_ratio:.2f}倍"
                )
                st.caption(
                    f"日涨跌幅 {_format_percent(analog['daily_return'])}｜"
                    "成交量 / 前20日中位数 "
                    f"{volume_ratio_text}"
                    "｜普通换手率历史分位 "
                    f"{_format_percent(analog['turnover_percentile_250d'])}"
                    f"｜可比维度 {analog['comparable_dimension_count']} 项。"
                )
                st.write(analog["comparison_summary"])
                if st.button(
                    "用这个日期进入 Historical Lens",
                    width="stretch",
                    key=(
                        f"anomaly_analog_{company['code']}_"
                        f"{selected['date']}_{analog['date']}"
                    ),
                ):
                    st.session_state["historical_prefill_date"] = (
                        analog["date"]
                    )
                    st.session_state["historical_prefill_context"] = (
                        f"与 {selected['date']} 规则相似："
                        f"{analog['event_type']}"
                    )
                    _switch_page("historical")

    report_html = build_anomaly_report_card_html(
        company,
        selected,
        evidence_chain,
        market_source=market_source,
        turnover_source=turnover_source,
        analogs=analogs,
        historical_lens_url=(
            "https://fangzhengai.wang/render_historical_lens_page"
        ),
    )
    st.markdown("#### 保存本次研究")
    st.caption(
        "下载文件可离线打开，并可通过浏览器“打印”另存为 PDF；"
        "报告保留数据来源、公告链接和时间隔离说明。"
    )
    st.download_button(
        "下载异动研究报告（HTML）",
        data=report_html.encode("utf-8"),
        file_name=(
            f"WFZ_{company['code']}_{selected['date']}_异动研究报告.html"
        ),
        mime="text/html",
        width="stretch",
        key=f"anomaly_report_{company['code']}_{selected['date']}",
    )

    action_columns = st.columns(2)
    if action_columns[0].button(
        "进入 Historical Lens 完整复盘",
        type="primary",
        width="stretch",
        key=(
            f"anomaly_historical_{company['code']}_{selected['date']}"
        ),
    ):
        st.session_state["historical_prefill_date"] = selected["date"]
        st.session_state["historical_prefill_context"] = (
            selected["event_type"]
        )
        _switch_page("historical")
    if action_columns[1].button(
        "查看完整K线",
        width="stretch",
        key=f"anomaly_market_{company['code']}",
    ):
        _switch_page("market")

    with st.expander("查看扫描方法与限制"):
        st.write(
            "成交量基准只使用目标日期之前20个交易日，不把目标日自身"
            "放进中位数。涨停候选优先使用公开行情源的涨跌幅字段；"
            "字段缺失时才用页面所选价格口径的相邻收盘价计算。"
        )
        st.write(
            "历史分位只使用每个异常日之前最多250个有效交易日，"
            "至少需要20个样本；不会把目标日自身或未来交易日放入比较。"
            "普通换手率达到历史90%分位才进入候选；"
            "它仍不等同于有效换手率。"
        )
        st.write(
            "新股上市初期、重新上市、退市整理首日和其他无涨跌幅限制"
            "情形仍需交易所数据复核。进入 Historical Lens 后，公告仍按"
            "公开日期过滤，扫描结果不会绕过时间隔离。"
        )


def _load_company_research_data(
    company: CompanyIdentity,
) -> tuple[pd.DataFrame | None, MarketMetrics | None, pd.DataFrame | None]:
    """Load market history and announcements independently and safely."""
    end_date = date.today()
    research_start = end_date - timedelta(
        days=DEFAULT_RESEARCH_LOOKBACK_DAYS
    )
    market_frame: pd.DataFrame | None = None
    metrics: MarketMetrics | None = None
    announcements: pd.DataFrame | None = None
    market_frame, announcements, _, _ = load_company_research_sources(
        company["code"],
        research_start.isoformat(),
        end_date.isoformat(),
        "qfq",
    )
    if market_frame is not None and not market_frame.empty:
        try:
            metrics = calculate_market_metrics(market_frame)
        except ValueError:
            metrics = None
    return market_frame, metrics, announcements


def _run_comprehensive_research(
    company: CompanyIdentity,
) -> ComprehensiveResearchBrief:
    """Run five independent research lanes without hiding source failures."""
    end_date = date.today()
    start_date = end_date - timedelta(days=DEFAULT_RESEARCH_LOOKBACK_DAYS)
    data_errors: list[str] = []
    market_frame: pd.DataFrame | None = None
    market_metrics: MarketMetrics | None = None
    market_activity: MarketActivityEvidence | None = None
    market_source = "公开行情适配器"
    turnover_source = "暂未取得"

    (
        market_frame,
        announcement_frame,
        market_error,
        announcement_error,
    ) = load_company_research_sources(
        company["code"],
        start_date.isoformat(),
        end_date.isoformat(),
        "qfq",
    )

    if market_error:
        data_errors.append(f"行情证据链：{market_error}")
    elif market_frame is not None:
        try:
            market_metrics = calculate_market_metrics(market_frame)
            market_activity = calculate_market_activity(
                market_frame,
                company,
            )
        except ValueError as error:
            data_errors.append(f"行情证据链：{error}")
        market_source = str(
            market_frame.attrs.get("source", market_source)
        )
        turnover_source = str(
            market_frame.attrs.get("turnover_source", turnover_source)
        )

    announcements: list[Mapping[str, object]] | None
    announcements_status = ""
    if announcement_error:
        announcements = None
        announcements_status = "官方公告源本次未完成核验"
        data_errors.append(f"官方公告证据链：{announcement_error}")
    elif announcement_frame is not None:
        announcements = announcement_frame.to_dict("records")
        announcements_status = f"已核验公告 {len(announcements)} 条"
    else:
        announcements = None
        announcements_status = "官方公告源本次未完成核验"

    latest_annual_report: Mapping[str, object] | None = None
    if announcement_frame is not None:
        try:
            selected_report = select_latest_annual_report(announcement_frame)
        except ValueError as error:
            data_errors.append(f"年度报告定位证据链：{error}")
        else:
            if selected_report is not None:
                latest_annual_report = selected_report.to_dict()

    financial_history = None
    if company["code"] in verified_financial_history_codes():
        try:
            records = load_verified_financial_history(company["code"])
            financial_history = select_financial_history_as_of(
                records,
                end_date,
            )
        except ValueError as error:
            data_errors.append(f"财务历史证据链：{error}")

    industry_profile = None
    try:
        industry_profile = next(
            (
                profile
                for profile in load_company_industry_catalog()
                if profile["company_code"] == company["code"]
            ),
            None,
        )
    except ValueError as error:
        data_errors.append(f"行业证据链：{error}")

    # Reuse only a compact same-company result already created by the user.
    # The comprehensive run must not download and parse another large PDF.
    financial_snapshot: Mapping[str, object] | None = None
    stored_snapshot = st.session_state.get("on_demand_financial_snapshot")
    if isinstance(stored_snapshot, Mapping):
        snapshot_company = stored_snapshot.get("company")
        if (
            isinstance(snapshot_company, Mapping)
            and snapshot_company.get("canonical_code")
            == company["canonical_code"]
        ):
            financial_snapshot = stored_snapshot

    public_history = _matching_public_financial_history(company)
    if public_history is None and (financial_history is not None or financial_snapshot is None):
        try:
            public_history = load_public_financial_history(company["code"], company["name"], _utc_today().isoformat())
            _remember_public_financial_history(public_history)
        except (DataSourceError, ValueError) as error:
            data_errors.append(f"公开财务证据链：{error}")

    return build_comprehensive_research_brief(
        company,
        market_metrics=market_metrics,
        market_activity=market_activity,
        market_source=market_source,
        turnover_source=turnover_source,
        announcements=announcements,
        announcements_status=announcements_status,
        latest_annual_report=latest_annual_report,
        financial_history=financial_history,
        financial_snapshot=financial_snapshot,
        public_financial_history=public_history,
        industry_profile=industry_profile,
        generated_on=end_date,
        data_errors=data_errors,
    )


def _show_research_conclusion_card(
    brief: ComprehensiveResearchBrief,
) -> None:
    """Show the ranked first-pass conclusion before detailed evidence."""
    conclusion = brief["conclusion"]
    primary_key = conclusion["primary_key"]
    with st.container(border=True):
        st.caption("公司研究结论卡 · FIRST-PASS RESEARCH")
        st.markdown("## 当前最值得关注")
        if primary_key == "evidence_gap":
            st.error(conclusion["headline"])
        elif primary_key in {"no_rule_triggered", "initial_research"}:
            st.info(conclusion["headline"])
        else:
            st.warning(conclusion["headline"])
        st.write(conclusion["explanation"])

        st.markdown("#### 财务、市场与官方动态")
        pillar_columns = st.columns(3)
        for column, pillar in zip(
            pillar_columns,
            conclusion["pillars"],
            strict=True,
        ):
            with column:
                with st.container(border=True):
                    st.markdown(f"**{pillar['label']}**")
                    if pillar["state"] == "attention":
                        st.warning(pillar["status_label"])
                    elif pillar["state"] == "clear":
                        st.info(pillar["status_label"])
                    else:
                        st.error(pillar["status_label"])
                    st.write(pillar["summary"])
                    st.caption(f"依据：{pillar['basis']}")

        question_column, evidence_column = st.columns([3, 2])
        with question_column:
            st.markdown("**下一步最值得核验的问题**")
            st.write(conclusion["next_question"])
        with evidence_column:
            st.markdown("**本次证据状态**")
            st.write(conclusion["evidence_summary"])
        st.caption(
            "这是研究阅读顺序，不是公司评分、上涨概率或买卖建议。"
        )


def _show_comprehensive_research_brief(
    brief: ComprehensiveResearchBrief,
    focus_dimensions: list[str] | None = None,
) -> None:
    """Display one evidence-first research run and its audit trail."""
    status_labels = {
        "verified": "已核验",
        "partial": "部分证据",
        "unavailable": "暂不可用",
    }
    _show_research_conclusion_card(brief)
    st.markdown("### 正反证据与未知")
    st.caption("正负只表示选定财务指标的同比方向，不代表公司整体好坏；分化不自动等于数据错误。")
    balance = brief.get("evidence_balance", {})
    for key, label in (("positive", "正面观察"), ("negative", "负面观察"), ("conflicting", "方向分化或待核对"), ("unknown", "未知与限制")):
        with st.expander(label, expanded=True):
            items = balance.get(key, [])
            if not items:
                st.caption("本次没有形成此类观察；不代表此类证据不存在。")
            for item in items:
                if isinstance(item, dict):
                    st.write(item["text"])
                    st.caption(f"年报页码：{item.get('page') or '待核验'}")
                    if item.get("source_url"):
                        st.link_button("查看对应年报", item["source_url"], key=f"balance_{key}_{item['text']}")
                    if item.get("previous_source_url"):
                        st.link_button("查看比较期年报", item["previous_source_url"], key=f"balance_prev_{key}_{item['text']}")
                        st.caption(f"比较期年报页码：{item.get('previous_page') or '待核验'}")
                    if item.get("candidate_source_url") and str(item["candidate_source_url"]).startswith("https://emweb.securities.eastmoney.com/"):
                        st.link_button("查看公开财务候选来源", item["candidate_source_url"], key=f"balance_public_{key}_{item['text']}")
                        st.caption(f"公开源版本日期：{item.get('candidate_updated_date') or '待核验'}")
                else:
                    st.write(item)
    if brief.get("public_financial_history") is not None:
        history = validate_public_financial_history(brief["public_financial_history"])
        with st.expander("本次多年公开财务数据与来源（待核验）"):
            st.warning(history["limitation"])
            st.caption(f"取数时间：{history['fetched_at']}")
            st.link_button("查看公开数据源", history["source_url"])
            st.dataframe(pd.DataFrame(_public_financial_display_rows(history)), hide_index=True, width="stretch", column_config=_public_financial_column_config())

    st.markdown("### 详细证据与分析")
    st.markdown("#### 综合研究状态")
    summary_columns = st.columns(4)
    summary_columns[0].metric(
        "证据覆盖率",
        f"{brief['coverage_ratio']:.0%}",
    )
    summary_columns[1].metric("覆盖状态", brief["coverage_label"])
    summary_columns[2].metric(
        "已核验证据链",
        f"{brief['verified_lane_count']} / 5",
    )
    summary_columns[3].metric(
        "确定性观察",
        f"{len(brief['findings'])} 项",
    )
    st.progress(
        brief["coverage_ratio"],
        text=(
            "这里衡量本次取得的数据范围，不代表公司质量、"
            "上涨概率或结论正确概率。"
        ),
    )

    st.markdown("#### 五条证据链")
    evidence_lanes = brief["evidence_lanes"]
    for start in range(0, len(evidence_lanes), 3):
        batch = evidence_lanes[start : start + 3]
        columns = st.columns(len(batch))
        for column, lane in zip(columns, batch, strict=True):
            with column:
                with st.container(border=True):
                    st.markdown(f"**{lane['label']}**")
                    if lane["status"] == "verified":
                        st.success(status_labels[lane["status"]])
                    elif lane["status"] == "partial":
                        st.warning(status_labels[lane["status"]])
                    else:
                        st.error(status_labels[lane["status"]])
                    st.write(lane["summary"])
                    st.caption(
                        f"来源：{lane['source']}｜"
                        f"截止：{lane['as_of_date'] or '不适用'}"
                    )
                    st.caption(lane["limitation"])
                    if lane["source_url"]:
                        st.link_button(
                            "查看官方证据 ↗",
                            lane["source_url"],
                            width="stretch",
                        )

    st.markdown("#### 确定性研究观察")
    if not brief["findings"]:
        st.warning(
            "当前证据不足，系统没有使用旧样例或 AI 猜测生成观察。"
        )
    category_group = {"财务质量": "财务与经营", "财务快照": "财务与经营",
                      "公开财务候选": "财务与经营", "市场表现": "行情与交易",
                      "交易活跃度": "行情与交易", "行业位置": "行业与同行",
                      "官方披露": "公告与风险", "年度报告": "财务与经营"}
    findings = sorted(brief["findings"], key=lambda item: 0 if category_group.get(item["category"]) in (focus_dimensions or []) else 1)
    for index, finding in enumerate(findings, start=1):
        with st.container(border=True):
            heading_column, status_column = st.columns([4, 1])
            heading_column.markdown(
                f"**{index}. {finding['category']}｜"
                f"{finding['headline']}**"
            )
            status_column.caption(status_labels[finding["status"]])
            st.write(finding["statement"])
            st.caption(f"依据：{finding['basis']}")
            if finding["source_url"]:
                st.link_button("查看对应官方原文 ↗", finding["source_url"])

    company = brief["company"]
    report_html = build_comprehensive_research_report_html(
        brief,
        radar_context=_matching_radar_research_context(company),
    )
    audit_payload = build_comprehensive_research_audit_payload(
        brief,
        radar_context=_matching_radar_research_context(company),
    )
    st.markdown("#### 保存本次综合研究")
    report_column, audit_column = st.columns(2)
    with report_column:
        st.download_button(
            "下载综合研究简报（HTML）",
            data=report_html.encode("utf-8"),
            file_name=(
                f"WFZ_{company['code']}_{brief['generated_on']}_"
                "综合研究简报.html"
            ),
            mime="text/html",
            width="stretch",
            key=f"comprehensive_report_{company['canonical_code']}",
        )
    with audit_column:
        st.download_button(
            "下载可审计数据包（JSON）",
            data=json.dumps(
                audit_payload,
                ensure_ascii=False,
                indent=2,
            ),
            file_name=(
                f"WFZ_{company['code']}_{brief['generated_on']}_"
                "综合研究审计包.json"
            ),
            mime="application/json",
            width="stretch",
            key=f"comprehensive_audit_{company['canonical_code']}",
        )
    st.caption(
        "HTML 适合离线阅读或打印为 PDF；JSON 保留同一份证据、"
        "执行轨迹、雷达来源和 SHA-256 证据指纹，便于系统复核。"
    )

    st.markdown("#### 下一步核验任务")
    action_columns = st.columns(2)
    for index, action in enumerate(brief["actions"]):
        with action_columns[index % 2]:
            if st.button(
                f"P{action['priority']}｜{action['label']}",
                width="stretch",
                key=(
                    f"comprehensive_action_{company['code']}_"
                    f"{action['page']}"
                ),
            ):
                _switch_page(action["page"])
            st.caption(action["reason"])

    if st.button("进入同行财务比较", key=f"diagnosis_peer_{company['code']}"):
        _switch_page("comparison")
    st.caption("同行范围需在比较页核验行业和报表口径；不能由同行标签推断竞争地位。")

    with st.expander("查看 Agent 执行轨迹与失败隔离", expanded=False):
        for step in brief["trace"]:
            st.markdown(
                f"**{step['sequence']:02d}｜{step['agent']}｜"
                f"{status_labels[step['status']]}**"
            )
            st.write(step["task"])
            st.caption(step["output"])

    with st.expander("查看研究限制", expanded=True):
        for limitation in brief["limitations"]:
            st.write(f"- {limitation}")


def _write_comprehensive_brief_to_research_case(
    company: CompanyIdentity,
    brief: Mapping[str, object],
) -> None:
    """Append a compact validated summary after an explicit research run."""
    if st.session_state.get(RESEARCH_CASE_STORAGE_STATUS_KEY) == "invalid":
        st.session_state["_wfz_research_case_writeback_error"] = (
            "本机案件档案无法安全读取，本次综合研究没有覆盖原档案。"
        )
        return
    if RESEARCH_CASE_PENDING_SESSION_KEY in st.session_state:
        st.session_state["_wfz_research_case_writeback_error"] = (
            "上一项案件更新仍在保存，本次结果暂未写入；请返回案件工作台重试。"
        )
        return

    original_store = _research_case_store_snapshot()
    try:
        working_store, case = _ensure_company_research_case(
            original_store,
            company,
        )
        emitted_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        patch = build_comprehensive_research_case_patch(
            case,
            brief,
            patch_id=f"comprehensive:{company['canonical_code']}:{uuid4().hex}",
            emitted_at=emitted_at,
        )
        updated_store = _reduce_research_case_command(
            working_store,
            "apply_patch",
            patch=patch,
        )
        public_history = brief.get("public_financial_history")
        if public_history is not None:
            updated_case = updated_store["cases"][case["case_id"]]
            public_patch = build_public_financial_case_patch(updated_case, public_history, emitted_at=emitted_at)
            updated_store = _reduce_research_case_command(updated_store, "apply_patch", patch=public_patch)
        _stage_research_case_store(
            updated_store,
            base_store_revision=int(original_store["store_revision"]),
        )
    except (
        ValueError,
        ResearchCaseCapacityError,
        ResearchCaseConflictError,
        ResearchCaseValidationError,
    ) as error:
        st.session_state["_wfz_research_case_writeback_error"] = str(error)
        return
    st.session_state["_wfz_research_case_writeback_notice"] = (
        "综合研究已写入同一份研究案件；只保存紧凑摘要与有效引用，"
        "没有保存PDF、图表或完整数据表。"
    )


def _execute_comprehensive_research(company: CompanyIdentity) -> None:
    """Run and store one brief before navigation or after manual refresh."""
    # Never show a previous company's brief while the new run is starting.
    st.session_state.pop(COMPREHENSIVE_BRIEF_KEY, None)
    st.session_state.pop(COMPREHENSIVE_ELAPSED_KEY, None)
    started_at = perf_counter()
    with st.status(
        "正在并行读取行情与官方公告……",
        expanded=True,
    ) as run_status:
        st.write("公司身份已确认，正在同时执行两条外部数据链。")
        brief_result = _run_comprehensive_research(company)
        st.write("公开数据读取完成，正在生成证据覆盖与核验任务。")
        elapsed_seconds = perf_counter() - started_at
        run_status.update(
            label=f"综合研究已完成｜用时 {elapsed_seconds:.1f} 秒",
            state="complete",
            expanded=False,
        )
    st.session_state[COMPREHENSIVE_BRIEF_KEY] = brief_result
    st.session_state[COMPREHENSIVE_ELAPSED_KEY] = elapsed_seconds
    _write_comprehensive_brief_to_research_case(company, brief_result)


def render_comprehensive_research_page() -> None:
    """Render the one-click coordinator across existing research modules."""
    apply_product_theme()
    _sync_research_case_store()
    show_compact_page_header(
        "旗舰 / 个股多维诊断与证据验证 · COMPREHENSIVE AGENT",
        "个股多维诊断 Agent",
        "输入一家中国上市公司，自动串联经营与财务证据、行情与交易特征、"
        "官方公告和年度报告，生成可下载、可追溯的研究简报。系统明确区分"
        "已核验事实、待继续核验的问题和当前无法取得的信息。",
    )
    company = _selected_company()
    if company is None:
        st.info("请先选择一家研究公司。")
        _render_company_search(
            key_prefix="comprehensive",
            navigate_on_success=False,
            auto_run_comprehensive=True,
            submit_disabled=not _research_case_write_ready(),
        )
        company = _selected_company()
    if company is None:
        show_product_footer()
        return

    _show_company_banner(company)
    _show_radar_research_context(company)
    from src.diagnosis_focus import select_diagnosis_focus

    question = st.text_input(
        "你想重点了解什么？", placeholder="例如：利润增长是否有现金流支撑？",
        max_chars=200, key=f"diagnosis_question_{company['canonical_code']}",
    )
    try:
        profile = next((p for p in load_company_industry_catalog()
                        if p['company_code'] == company['code']), None)
    except ValueError:
        profile = None
    focus = select_diagnosis_focus(question, str(profile.get('disclosed_industry', '')) if profile else '')
    st.caption("本次重点：" + "、".join(focus['dimensions']))
    st.caption(focus['industry_note'])
    if not focus['question_recognised']:
        st.info("暂未识别问题对应的维度，先展示全部证据；可尝试使用现金流、估值或风险等关键词。")
    st.info(
        "这次运行按需读取公开数据，不会提前下载全市场资料；"
        "某个来源失败时，其他证据链仍会继续，并明确标记缺口。"
        "综合研究不会重复解析大型PDF；如需单期财务数据，请先生成"
        "财务快照再重新运行。"
    )
    brief = st.session_state.get(COMPREHENSIVE_BRIEF_KEY)
    has_matching_brief = isinstance(brief, dict) and brief.get(
        "company", {}
    ).get("canonical_code") == company["canonical_code"]
    manual_run_requested = st.button(
        (
            "重新运行并刷新公开数据"
            if has_matching_brief
            else "运行个股多维诊断 Agent"
        ),
        type="primary",
        width="stretch",
        key=f"run_comprehensive_{company['canonical_code']}",
        disabled=not _research_case_write_ready(),
    )
    if manual_run_requested:
        _execute_comprehensive_research(company)

    writeback_error = st.session_state.pop(
        "_wfz_research_case_writeback_error",
        None,
    )
    if isinstance(writeback_error, str) and writeback_error:
        st.error(f"案件写入失败：{writeback_error}")
    writeback_notice = st.session_state.pop(
        "_wfz_research_case_writeback_notice",
        None,
    )
    if isinstance(writeback_notice, str) and writeback_notice:
        st.success(writeback_notice)

    brief = st.session_state.get(COMPREHENSIVE_BRIEF_KEY)
    if not isinstance(brief, dict) or brief.get("company", {}).get(
        "canonical_code"
    ) != company["canonical_code"]:
        st.caption(
            "点击运行后，本页会生成五条证据链、确定性观察、"
            "Agent 执行轨迹和下一步核验任务。"
        )
        show_product_footer()
        return

    _show_comprehensive_research_brief(brief, focus['dimensions'])  # type: ignore[arg-type]
    st.markdown("### AI 辅助聚焦")
    st.caption("可选：点击后会将问题与本次观察发送至 OpenAI；请勿输入个人敏感信息。模型输出为待核验推断，具体数字由程序计算。")
    if st.button("用 AI 选择相关证据", key=f"diagnosis_llm_{company['code']}"):
        from src.diagnosis_llm import select_evidence_with_llm
        source_findings = [f"{f['category']}｜{f['statement']}｜依据：{f['basis']}" for f in brief['findings']]
        llm_result = select_evidence_with_llm(question or "总结值得继续核验的证据", source_findings)
        st.info(llm_result['message'])
        if llm_result['status'] == 'completed':
            st.write("AI 分析推断（需人工核验）：" + llm_result['interpretation'])
            st.write("建议核验的问题：" + llm_result['question'])
            st.caption("关联证据：")
        for index, item in zip(llm_result.get('ids', []), llm_result['items'], strict=True):
            st.write(item)
            url = brief['findings'][index].get('source_url')
            if url:
                st.link_button("查看引用原文", url, key=f"llm_source_{company['code']}_{index}")
    elapsed_seconds = st.session_state.get(COMPREHENSIVE_ELAPSED_KEY)
    if isinstance(elapsed_seconds, (int, float)):
        st.caption(
            f"本次综合研究用时 {elapsed_seconds:.1f} 秒；一小时内重复研究"
            "同一家公司通常会直接复用缓存。"
        )
    show_product_footer()


def render_home_page() -> None:
    """Render the platform home with two clear primary modules."""
    apply_product_theme()
    show_platform_identity()
    show_platform_modules()
    st.markdown(
        """
        <aside class="wfz-home-note">
            <div class="wfz-home-note-mark">↗</div>
            <div>
                <strong>同一套判断力，两种训练场。</strong>
                游戏负责让你学会提问，研究桌负责让你拿真实资料验证。
                这里训练的是研究过程，不预测股价，也不提供买卖建议。
            </div>
        </aside>
        """,
        unsafe_allow_html=True,
    )
    show_product_footer()


def _start_historical_game_mission() -> None:
    """Save the cross-module brief before the player finds its research tool."""
    mission = HISTORICAL_GAME_MISSION
    company = build_company_identity(
        mission["company_code"],
        mission["company_name"],
    )
    _store_selected_company(company)
    st.session_state["historical_game_mission_id"] = mission["mission_id"]
    saved_answer = st.session_state.get("historical_game_mission_answer")
    st.session_state["historical_prefill_date"] = (
        str(saved_answer)
        if saved_answer
        else mission["initial_date"].isoformat()
    )
    st.session_state["historical_prefill_context"] = (
        "《消失的现金》｜开放调查01"
    )
    _switch_page("workspace")


_CASH_GAME_STEPS = (
    ("入局", "建立身份｜签收案卷"),
    ("教学", "两种真相｜利润与现金"),
    ("练习", "双钟归因｜解释利润与现金差额"),
    ("探索", "办公室搜查｜寻找文件"),
    ("研读", "多材料阅读｜提取字段"),
    ("核验", "交叉核验｜划清时点"),
    ("证据链", "证据拼合｜四环闭合"),
    ("判断", "结论答辩｜审查席"),
    ("迁移", "开放调查｜两只时钟"),
)


_CASH_GAME_SCENE_META: dict[str, tuple[int, str, str, str]] = {
    "briefing": (
        2,
        "零基础教学｜两种真相",
        "分清利润与现金分别在回答什么问题。",
        "如果你认为利润等于到账，这起案件已经领先你一步。",
    ),
    "practice": (
        3,
        "双钟归因｜差额从哪里来",
        "判断哪些事实改变利润，哪些事实改变真实现金。",
        "日期只能划边界；如果只会排序，这一幕不会放你过去。",
    ),
    "timing_completed": (
        3,
        "双钟归因｜签发调查令",
        "把差额变成可核验的收入、应收与回款问题。",
        "解释差额只是起点；敢不敢让证据推翻自己，才是研究。",
    ),
    "completed": (
        3,
        "双钟归因｜签发调查令",
        "把差额变成可核验的收入、应收与回款问题。",
        "解释差额只是起点；敢不敢让证据推翻自己，才是研究。",
    ),
    "investigation": (
        4,
        "办公室探索｜失序现场",
        "在办公室找到六份文件；先找，不要急着作答。",
        "文件看起来越正式，越不代表它有资格作证。",
    ),
    "reading": (
        5,
        "多材料研读｜字缝里的时间",
        "从合同、验收、账龄和回单中提取日期、金额与证据来源。",
        "真正的线索常常躲在页脚、附言和付款条款里。",
    ),
    "cross_check": (
        6,
        "交叉核验｜报告期末的边界",
        "区分报告期末已经发生的事实与期后才出现的证据。",
        "把后来发生的事塞回年末，不叫分析，叫改写历史。",
    ),
    "evidence": (
        7,
        "证据拼合｜四环闭合",
        "选出恰好四份能够相互核验的材料。",
        "多选一份不是谨慎，是你还没有决定相信什么。",
    ),
    "evidence_completed": (
        7,
        "证据拼合｜四环闭合",
        "复核已经闭合的证据链，并守住结论边界。",
        "材料找齐只是开始，知道它们不能证明什么才是研究。",
    ),
    "defense": (
        8,
        "结论答辩｜审查席",
        "连续完成结论、边界与核验行动三轮答辩。",
        "委员会允许你犹豫，不允许你把猜测包装成结论。",
    ),
    "defense_failed": (
        8,
        "结论答辩｜审查席",
        "当前听证已重置；前七幕证据与已通过轮次仍然保留。",
        "被否决的是这次陈述，不是你已经证明过的事实。",
    ),
    "case_completed": (
        8,
        "结论答辩｜审查席",
        "核对委员会记录，并接收真实历史调查委托。",
        "你通过的不是一道题，而是一轮对判断边界的追问。",
    ),
    "migration": (
        9,
        "开放调查｜两只时钟",
        "离开案件，在真实研究区域寻找首次可见的公开证据。",
        "这一次，系统不发线索。真正公开过的东西才算存在。",
    ),
    "migration_completed": (
        9,
        "首案封存｜拒绝用明天解释今天",
        "核验通关记录并生成荣誉档案。",
        "你没有猜中真相。你证明了自己配得上结论。",
    ),
}


def _cash_game_scene_meta(stage: str) -> tuple[int, str, str, str]:
    """Return bounded display metadata for a durable game stage."""
    return _CASH_GAME_SCENE_META.get(stage, _CASH_GAME_SCENE_META["briefing"])


def _cash_game_owned_keepsakes() -> list[str]:
    """Return the player's durable keepsakes in canonical scene order."""
    keepsakes = normalise_keepsake_ids(
        st.session_state.get("cash_game_keepsakes")
    )
    st.session_state["cash_game_keepsakes"] = keepsakes
    return keepsakes


def _cash_game_inventory_html(current_step: int) -> str:
    """Build the compact nine-slot inventory shown below the scene route."""
    owned = set(_cash_game_owned_keepsakes())
    used = set(
        normalise_keepsake_ids(st.session_state.get("cash_game_used_hints"))
    ) & owned
    st.session_state["cash_game_used_hints"] = normalise_keepsake_ids(
        list(used)
    )
    slots: list[str] = []
    for mentor in CASH_GAME_MENTORS:
        is_owned = mentor.keepsake_id in owned
        is_used = mentor.keepsake_id in used
        state_class = "used" if is_used else ("owned" if is_owned else "empty")
        if mentor.step == current_step:
            state_class += " current"
        label = (
            f"{mentor.keepsake_name} · 已交付"
            if is_used
            else (mentor.keepsake_name if is_owned else "未发现")
        )
        mark = mentor.keepsake_mark if is_owned else "·"
        slots.append(
            f'<div class="wfz-keepsake-slot wfz-keepsake-slot--{state_class}" '
            f'title="{escape(label)}">'
            f'<span>{escape(mark)}</span><small>{mentor.step:02d}</small>'
            f'<b>{escape(label)}</b></div>'
        )
    return (
        '<div class="wfz-keepsake-inventory" aria-label="调查员信物栏">'
        '<strong>信物栏</strong>'
        f'<em>{len(owned)} / 9</em>'
        f'<div class="wfz-keepsake-slots">{"".join(slots)}</div></div>'
    )


def _show_cash_game_stage(
    step_number: int,
    title: str,
    subtitle: str,
    taunt: str,
    *,
    prologue: bool = False,
) -> None:
    """Render the single in-game HUD shared by the prologue and all scenes."""
    player_name = str(st.session_state.get("game_player_name", "")).strip()
    display_player = escape(player_name) if player_name else "身份待建立"
    step_value = "01" if prologue else f"{step_number:02d}"
    progress_text = "第 1 / 09 幕" if prologue else f"第 {step_number} / 09 幕"
    lives = int(st.session_state.get("cash_defense_lives", 3))
    lives_html = ""
    if not prologue and step_number == 8:
        life_dots = "".join(
            '<span class="wfz-game-life wfz-game-life--live"></span>'
            if index < lives
            else '<span class="wfz-game-life"></span>'
            for index in range(3)
        )
        lives_html = (
            '<div class="wfz-game-hud-item"><small>审查机会</small>'
            f'<strong class="wfz-game-lives">{life_dots}</strong></div>'
        )
    steps = []
    for index, (label, _) in enumerate(_CASH_GAME_STEPS, start=1):
        if prologue:
            if index == 1:
                state, state_class = "执行中", "current"
            else:
                state, state_class = "未授权", "locked"
        elif index < step_number:
            state, state_class = "已通过", "done"
        elif index == step_number:
            state, state_class = "执行中", "current"
        else:
            state, state_class = "未授权", "locked"
        steps.append(
            f'<div class="wfz-learning-step wfz-learning-step--{state_class}">'
            f'<span>{index:02d}</span><strong>{escape(label)}</strong>'
            f'<small>{state}</small></div>'
        )
    stage_track_html = (
        ""
        if prologue
        else f'<div class="wfz-learning-loop">{"".join(steps)}</div>'
    )
    scene_heading_html = ""
    director_html = ""
    mentor = mentor_for_step(step_number)
    mentor_col = (mentor.step - 1) % 3
    mentor_row = (mentor.step - 1) // 3
    mentor_html = f"""
        <aside class="wfz-scene-mentor" aria-label="本幕导师">
            <div class="wfz-scene-mentor-portrait"
                 style="--mentor-col:{mentor_col};--mentor-row:{mentor_row};"></div>
            <div>
                <small>SCENE MENTOR · {escape(mentor.role)}</small>
                <strong>{escape(mentor.name)}</strong>
                <span>{escape(mentor.capability)}</span>
            </div>
        </aside>
    """
    if not prologue:
        scene_heading_html = f"""
            <div class="wfz-game-scene-heading">
                <div class="wfz-game-scene-number">SCENE {step_number:02d}</div>
                <div>
                    <div class="wfz-game-location">当前现场</div>
                    <h1>{escape(title)}</h1>
                    <p>{escape(subtitle)}</p>
                </div>
                {mentor_html}
            </div>
        """
        director_html = f"""
            <div class="wfz-game-director-line">
                <span>{escape(mentor.name)} · 思考提醒</span>
                <p>{escape(mentor.reminder)}</p>
            </div>
        """
    # ``st.html`` bypasses Markdown parsing. A missing optional HUD fragment
    # must never turn the remaining tags into a visible code block.
    st.html(
        f"""
        <section class="wfz-game-screen {'wfz-game-screen--intake' if prologue else ''}"
                 data-wfz-game-screen="true" data-game-step="{step_value}"
                 data-mentor-step="{mentor.step}"
                 data-game-mode="{'intake' if prologue else 'case'}">
            <div class="wfz-game-commandbar">
                <div class="wfz-game-case-mark">
                    <small>FANGZHENG AI · INVESTIGATION FILE</small>
                    <strong>CASE 01｜消失的现金</strong>
                </div>
                <div class="wfz-game-hud">
                    <div class="wfz-game-hud-item">
                        <small>调查员</small><strong>{display_player}</strong>
                    </div>
                    <div class="wfz-game-hud-item">
                        <small>案件位置</small><strong>{progress_text}</strong>
                    </div>
                    {lives_html}
                    <div class="wfz-game-save-state">
                        <span></span> 本机进度自动保存
                    </div>
                    <a class="wfz-game-exit" href="/" target="_self"
                       aria-label="退出案件并返回首页">
                        退出案件｜返回首页
                    </a>
                </div>
            </div>
            {stage_track_html}
            {"" if prologue else _cash_game_inventory_html(step_number)}
            {scene_heading_html}
            {mentor_html if prologue else ""}
            {director_html}
        </section>
        """
    )
    storage_status = st.session_state.get("_wfz_cash_game_storage_status")
    if storage_status == "unavailable":
        st.warning(
            "本机档案无法写入｜本次可以继续，但退出后可能无法续查。"
        )
    elif st.session_state.pop("_wfz_cash_game_restored", False):
        st.success("案件续接成功｜已返回你上次离开的现场。")


def _show_cash_evidence_documents(
    evidence_case: Mapping[str, object],
) -> dict[str, str]:
    """Render the changing office documents without revealing relevance."""
    option_labels: dict[str, str] = {}
    document_columns = st.columns(2)
    for index, document in enumerate(evidence_case["documents"]):
        document_label = (
            f"{index + 1}. {document['location']}｜{document['title']}"
        )
        option_labels[document_label] = str(document["document_id"])
        with document_columns[index % 2]:
            with st.expander(
                f"📁 {document['location']}｜{document['title']}"
            ):
                st.caption(document["document_type"])
                st.write(document["body"])
                st.caption(document["footer"])
    return option_labels


def _show_cash_visual_stage(
    step: int,
    title: str,
    objective: str,
    *,
    scene_label: str,
) -> None:
    """Place one full-scene mentor photograph behind the playable controls.

    The raster asset is deliberately separate from the controls: the game keeps
    real, accessible Streamlit inputs while looking like an investigation set
    instead of a stack of web forms.  Copy stays short because the task itself
    must be learned by interacting with the scene.
    """
    mentor = mentor_for_step(step)
    image_path = f"/app/static/cash-game-mentor-{step:02d}.png"
    st.html(
        f"""
        <section class="wfz-visual-stage" data-visual-step="{step}"
                 aria-label="第{step}幕：{escape(title)}">
            <img src="{image_path}" alt="{escape(mentor.name)}，{escape(mentor.role)}">
            <div class="wfz-visual-stage-copy">
                <small>SCENE {step:02d} · {escape(scene_label)}</small>
                <strong>{escape(title)}</strong>
                <p>{escape(objective)}</p>
            </div>
            <aside class="wfz-visual-stage-mentor">
                <small>{escape(mentor.role)}</small>
                <strong>{escape(mentor.name)}</strong>
                <span>{escape(mentor.reminder)}</span>
            </aside>
        </section>
        """
    )


def _render_cash_investigation_node_legacy(player_name: str) -> None:
    """Legacy Streamlit hotspot scene retained only for safe rollback."""
    _show_cash_visual_stage(
        4,
        "失序办公室",
        "八个位置里只有六份材料。点击房间中的物件取证；显眼不等于重要。",
        scene_label="INTERACTIVE SEARCH",
    )
    attempt_index = int(
        st.session_state.get("cash_evidence_attempt_index", 0)
    )
    evidence_case = build_cash_evidence_case(attempt_index)
    returned_feedback = st.session_state.pop(
        "cash_cross_check_feedback",
        st.session_state.pop("cash_evidence_feedback", None),
    )
    if isinstance(returned_feedback, str):
        st.warning(returned_feedback)
    documents_by_id = {
        str(document["document_id"]): document
        for document in evidence_case["documents"]
    }
    discovered_ids = [
        document_id
        for document_id in st.session_state.get(
            "cash_discovered_document_ids",
            [],
        )
        if document_id in documents_by_id
    ]
    st.session_state["cash_discovered_document_ids"] = discovered_ids

    search_targets: list[tuple[str, str | None]] = [
        (str(document["location"]), str(document["document_id"]))
        for document in evidence_case["documents"]
    ] + [
        ("窗边的水晶奖杯", None),
        ("写着 INVESTMENT 的咖啡杯", None),
    ]
    with st.container(key="cash_office_scene"):
        st.html(
            f"""
            <section class="wfz-office-search-scene">
                <div class="wfz-office-search-copy">
                    <span>04 · OFFICE SEARCH</span>
                    <strong>调查员 {escape(player_name)}，六份文件藏在八个位置里。</strong>
                    <p>点击画面中的发光物件。两处只是长得像线索的干扰项。</p>
                </div>
                <div class="wfz-office-search-count">
                    已发现 <strong>{len(discovered_ids)} / 6</strong>
                </div>
            </section>
            """
        )

        for hotspot_index, (location, document_id) in enumerate(search_targets):
            already_found = document_id in discovered_ids
            with st.container(key=f"cash_office_target_{hotspot_index}"):
                if st.button(
                    "✓" if already_found else "◉",
                    key=(
                        f"visual_office_target_{attempt_index}_"
                        f"{hotspot_index}"
                    ),
                    help=f"搜查｜{location}",
                    disabled=already_found,
                ):
                    if document_id is None:
                        st.session_state["cash_office_search_feedback"] = (
                            f"{location}很显眼，但没有日期、金额、"
                            "签章或来源。它只是现场干扰项。"
                        )
                    else:
                        st.session_state["cash_discovered_document_ids"] = [
                            *discovered_ids,
                            document_id,
                        ]
                        st.session_state["cash_office_search_feedback"] = (
                            f"已从{location}取得一份材料。先收进卷宗，"
                            "不代表它已经被认定为证据。"
                        )
                    st.rerun()

    with st.container(key="cash_office_hotspots"):
        st.caption("点击场景物件进行搜查｜不要根据物件名称预判价值")
        for start in range(0, len(search_targets), 4):
            target_columns = st.columns(4)
            for column, (location, document_id) in zip(
                target_columns,
                search_targets[start : start + 4],
                strict=True,
            ):
                already_found = document_id in discovered_ids
                with column:
                    if st.button(
                        (
                            f"已取证｜{location}"
                            if already_found
                            else f"搜查｜{location}"
                        ),
                        key=(
                            f"search_office_{attempt_index}_"
                            f"{document_id or location}"
                        ),
                        disabled=already_found,
                        width="stretch",
                    ):
                        if document_id is None:
                            st.session_state["cash_office_search_feedback"] = (
                                f"{location}很显眼，但没有日期、金额、签章或来源。"
                                "它可能只是干扰项。"
                            )
                        else:
                            st.session_state["cash_discovered_document_ids"] = [
                                *discovered_ids,
                                document_id,
                            ]
                            st.session_state["cash_office_search_feedback"] = (
                                f"已从{location}取得一份材料。先收进卷宗，不代表"
                                "它已经被认定为证据。"
                            )
                        st.rerun()

    feedback = st.session_state.pop("cash_office_search_feedback", None)
    if isinstance(feedback, str):
        st.info(feedback)

    if discovered_ids:
        with st.expander(
            f"已取得的材料｜{len(discovered_ids)} / 6",
            expanded=len(discovered_ids) == 6,
        ):
            for document_id in discovered_ids:
                document = documents_by_id[document_id]
                st.write(f"- {document['location']}｜{document['title']}")

    search_complete = len(discovered_ids) == len(documents_by_id)
    if search_complete:
        st.success("办公室搜查完成｜六份材料已封装，接下来逐页深读。")
    else:
        st.warning(
            "现场还没有搜查完整。不要只拿最像证据的文件就离开。"
        )
    if st.button(
        "结束搜查｜进入多材料深度研读",
        type="primary",
        width="stretch",
        key="finish_cash_investigation",
        disabled=not search_complete,
    ):
        _queue_cash_game_keepsake_reward(4, "reading")


_CASH_OFFICE_SEARCH_SCENE_VERSION = 2
_CASH_OFFICE_SEARCH_COMMAND_ID_PATTERN = re.compile(
    r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}\Z"
)
_CASH_OFFICE_SEARCH_COMMON_FIELDS = frozenset(
    {
        "schema_version",
        "command_id",
        "question_id",
        "revision",
        "action",
    }
)
_CASH_OFFICE_SEARCH_UI_ACTIONS = frozenset(
    {"go_back", "rename_player", "restart_game", "exit_game"}
)
_CASH_OFFICE_SEARCH_KEEPSAKE_ACTION = "discover_keepsake"
_CASH_OFFICE_SEARCH_LOCATION_SPECS: tuple[Mapping[str, object], ...] = (
    {
        "id": "meeting_projection",
        "label": "会议室投影幕布",
        "x": 21.3,
        "y": 30.3,
        "document_id": "executive_slide",
    },
    {
        "id": "locked_contract_cabinet",
        "label": "上锁的合同柜",
        "x": 75.3,
        "y": 42.0,
        "document_id": "contract_clause",
    },
    {
        "id": "tea_room_phone",
        "label": "茶水间遗落的手机",
        "x": 18.0,
        "y": 71.5,
        "document_id": "celebration_chat",
    },
    {
        "id": "printer_output_tray",
        "label": "打印机出纸托盘",
        "x": 60.0,
        "y": 50.5,
        "document_id": "signed_acceptance",
    },
    {
        "id": "finance_shared_drive",
        "label": "财务共享盘的深层文件夹",
        "x": 93.0,
        "y": 68.5,
        "document_id": "ar_subledger",
    },
    {
        "id": "shredder_archive_bag",
        "label": "碎纸机旁的待归档纸袋",
        "x": 84.0,
        "y": 66.0,
        "document_id": "post_period_receipt",
    },
    {
        "id": "crystal_award",
        "label": "窗边的水晶奖杯",
        "x": 91.0,
        "y": 24.0,
        "document_id": None,
    },
    {
        "id": "investment_mug",
        "label": "写着 INVESTMENT 的咖啡杯",
        "x": 59.8,
        "y": 79.0,
        "document_id": None,
    },
)


def _normalise_cash_office_search_command(
    raw_command: object,
    *,
    question_id: str,
    revision: int,
) -> dict[str, str]:
    """Validate one spatial-search command without trusting browser truth."""
    if not isinstance(raw_command, Mapping):
        raise ValueError("现场命令格式无效。请按当前画面重新搜查。")
    action = raw_command.get("action")
    if action == "discover_location":
        expected_fields = _CASH_OFFICE_SEARCH_COMMON_FIELDS | {"location_id"}
    elif (
        action == "finish_search"
        or action == _CASH_OFFICE_SEARCH_KEEPSAKE_ACTION
        or action in _CASH_OFFICE_SEARCH_UI_ACTIONS
    ):
        expected_fields = _CASH_OFFICE_SEARCH_COMMON_FIELDS
    else:
        raise ValueError("当前现场不接受这项操作。")
    if set(raw_command) != expected_fields:
        raise ValueError("现场命令字段不完整，或包含未公开字段。")

    schema_version = raw_command.get("schema_version")
    if (
        isinstance(schema_version, bool)
        or not isinstance(schema_version, int)
        or schema_version != 1
    ):
        raise ValueError("现场命令版本无效。请刷新本幕后重试。")
    command_id = raw_command.get("command_id")
    if not isinstance(command_id, str) or not (
        _CASH_OFFICE_SEARCH_COMMAND_ID_PATTERN.fullmatch(command_id)
    ):
        raise ValueError("现场命令编号无效。请刷新本幕后重试。")
    supplied_question_id = raw_command.get("question_id")
    if supplied_question_id != question_id:
        raise ValueError("这条搜查命令不属于当前卷宗。")
    supplied_revision = raw_command.get("revision")
    if (
        isinstance(supplied_revision, bool)
        or not isinstance(supplied_revision, int)
        or supplied_revision != revision
    ):
        raise ValueError(
            "这条搜查命令已经过期。请按当前画面重新操作。"
        )

    clean_command = {"action": str(action), "command_id": command_id}
    if action == "discover_location":
        location_id = raw_command.get("location_id")
        legal_location_ids = {
            str(spec["id"]) for spec in _CASH_OFFICE_SEARCH_LOCATION_SPECS
        }
        if (
            not isinstance(location_id, str)
            or location_id not in legal_location_ids
        ):
            raise ValueError("这个搜查位置不属于当前办公室。")
        clean_command["location_id"] = location_id
    return clean_command


def _initialise_cash_office_search_scene(
    evidence_case: Mapping[str, object],
    question_id: str,
) -> None:
    """Migrate old hotspot progress into the server-owned spatial scene."""
    raw_documents = evidence_case.get("documents", [])
    documents = raw_documents if isinstance(raw_documents, list) else []
    valid_document_ids = {
        str(document.get("document_id"))
        for document in documents
        if isinstance(document, Mapping)
        and isinstance(document.get("document_id"), str)
    }
    raw_discovered = st.session_state.get("cash_discovered_document_ids", [])
    discovered_ids: list[str] = []
    if isinstance(raw_discovered, (list, tuple)):
        for document_id in raw_discovered:
            if (
                isinstance(document_id, str)
                and document_id in valid_document_ids
                and document_id not in discovered_ids
            ):
                discovered_ids.append(document_id)
    st.session_state["cash_discovered_document_ids"] = discovered_ids

    collected_location_ids = [
        str(spec["id"])
        for spec in _CASH_OFFICE_SEARCH_LOCATION_SPECS
        if spec.get("document_id") in discovered_ids
    ]
    same_scene = (
        st.session_state.get("cash_office_search_version")
        == _CASH_OFFICE_SEARCH_SCENE_VERSION
        and st.session_state.get("cash_office_search_question_id")
        == question_id
    )
    legal_location_ids = {
        str(spec["id"]) for spec in _CASH_OFFICE_SEARCH_LOCATION_SPECS
    }
    searched_location_ids: list[str] = []
    raw_searched = st.session_state.get(
        "_wfz_cash_office_search_searched_location_ids", []
    )
    if same_scene and isinstance(raw_searched, (list, tuple)):
        for location_id in raw_searched:
            if (
                isinstance(location_id, str)
                and location_id in legal_location_ids
                and location_id not in searched_location_ids
            ):
                searched_location_ids.append(location_id)
    for location_id in collected_location_ids:
        if location_id not in searched_location_ids:
            searched_location_ids.append(location_id)

    if not same_scene:
        for key in (
            "_wfz_cash_office_search_feedback",
            "_wfz_cash_office_search_reveal",
            "_wfz_cash_office_search_last_command_id",
            "_wfz_cash_office_search_last_trigger_id",
            "_wfz_cash_office_search_draft_status",
        ):
            st.session_state.pop(key, None)
    st.session_state["cash_office_search_version"] = (
        _CASH_OFFICE_SEARCH_SCENE_VERSION
    )
    st.session_state["cash_office_search_question_id"] = question_id
    st.session_state[
        "_wfz_cash_office_search_searched_location_ids"
    ] = searched_location_ids
    if not same_scene:
        st.session_state["cash_office_search_revision"] = len(
            searched_location_ids
        )
    else:
        current_revision = st.session_state.get("cash_office_search_revision", 0)
        if isinstance(current_revision, bool) or not isinstance(
            current_revision, int
        ):
            current_revision = 0
        st.session_state["cash_office_search_revision"] = max(
            current_revision, len(searched_location_ids)
        )


def _set_cash_office_search_feedback(
    *,
    tone: str,
    title: str,
    message: str,
    reveal: Mapping[str, str] | None = None,
) -> None:
    st.session_state["_wfz_cash_office_search_feedback"] = {
        "tone": tone[:20],
        "title": title[:90],
        "message": message[:240],
    }
    if reveal is None:
        st.session_state.pop("_wfz_cash_office_search_reveal", None)
    else:
        st.session_state["_wfz_cash_office_search_reveal"] = dict(reveal)


def _cash_office_search_public_state(
    evidence_case: Mapping[str, object],
    player_name: str,
) -> dict[str, object]:
    """Return public presentation state with no undiscovered document truth."""
    raw_documents = evidence_case.get("documents", [])
    documents = raw_documents if isinstance(raw_documents, list) else []
    documents_by_id = {
        str(document["document_id"]): document
        for document in documents
        if isinstance(document, Mapping)
        and isinstance(document.get("document_id"), str)
    }
    discovered_ids = [
        document_id
        for document_id in st.session_state.get(
            "cash_discovered_document_ids", []
        )
        if document_id in documents_by_id
    ]
    searched_location_ids = set(
        st.session_state.get(
            "_wfz_cash_office_search_searched_location_ids", []
        )
    )
    public_locations: list[dict[str, object]] = []
    for spec in _CASH_OFFICE_SEARCH_LOCATION_SPECS:
        document_id = spec.get("document_id")
        location_id = str(spec["id"])
        if document_id in discovered_ids:
            status = "collected"
        elif document_id is None and location_id in searched_location_ids:
            status = "decoy"
        else:
            status = "unsearched"
        public_locations.append(
            {
                "id": location_id,
                "label": str(spec["label"]),
                "x": float(spec["x"]),
                "y": float(spec["y"]),
                "status": status,
            }
        )

    mentor = mentor_for_step(4)
    known_keepsakes = set(_cash_game_owned_keepsakes()) | set(
        normalise_keepsake_ids(
            st.session_state.get("cash_game_pending_keepsakes")
        )
    )
    last_explanation = str(
        st.session_state.get("cash_case_last_explanation", "")
    ).strip()
    handoff_body = (
        last_explanation[:220]
        if last_explanation
        else (
            "第3幕已把利润与现金拆开。"
            "现在按三条调查边界寻找材料。"
        )
    )
    return {
        "player_name": player_name,
        "scene_title": "失序办公室｜空间取证",
        "objective": (
            "在八个真实物件中找齐六份材料；显眼不等于重要。"
        ),
        "locations": public_locations,
        "discovered_documents": [
            {
                "document_id": document_id,
                "location": str(
                    documents_by_id[document_id].get("location", "")
                ),
                "title": str(documents_by_id[document_id].get("title", "")),
                "document_type": str(
                    documents_by_id[document_id].get("document_type", "")
                ),
            }
            for document_id in discovered_ids
        ],
        "count": len(discovered_ids),
        "required_count": len(documents_by_id),
        "search_complete": len(discovered_ids) == len(documents_by_id),
        "npc": {
            "name": mentor.name,
            "role": mentor.role,
            "line": mentor.reminder,
        },
        "handoff": {
            "title": "双时钟调查令｜已签发",
            "body": handoff_body,
            "orders": [
                {
                    "id": "income_boundary",
                    "title": "调查令 01｜收入边界",
                    "objective": "核对合同与验收，确认收入何时赚到。",
                },
                {
                    "id": "receivable_existence",
                    "title": "调查令 02｜应收存在",
                    "objective": "核对年末余额、到期日和客户构成。",
                },
                {
                    "id": "subsequent_cash",
                    "title": "调查令 03｜期后回款",
                    "objective": "追查报告期后是否真实到账。",
                },
            ],
        },
        "feedback": st.session_state.get(
            "_wfz_cash_office_search_feedback", {}
        ),
        "reveal": st.session_state.get("_wfz_cash_office_search_reveal", {}),
        "acknowledged_command_id": st.session_state.get(
            "_wfz_cash_office_search_last_command_id", ""
        ),
        "draft_status": st.session_state.get(
            "_wfz_cash_office_search_draft_status", "idle"
        ),
        "keepsake_discovered": mentor.keepsake_id in known_keepsakes,
    }


def _process_cash_office_search_command(
    evidence_case: Mapping[str, object],
    *,
    question_id: str,
    raw_command: object,
) -> None:
    """Apply a validated scene command to authoritative Python progress."""
    candidate_command_id = (
        raw_command.get("command_id")
        if isinstance(raw_command, Mapping)
        else None
    )
    if (
        isinstance(candidate_command_id, str)
        and candidate_command_id
        and candidate_command_id
        == st.session_state.get("_wfz_cash_office_search_last_trigger_id")
    ):
        return
    revision = int(st.session_state.get("cash_office_search_revision", 0))
    try:
        command = _normalise_cash_office_search_command(
            raw_command,
            question_id=question_id,
            revision=revision,
        )
    except ValueError as error:
        can_deduplicate = isinstance(candidate_command_id, str) and bool(
            _CASH_OFFICE_SEARCH_COMMAND_ID_PATTERN.fullmatch(
                candidate_command_id
            )
        )
        if can_deduplicate:
            st.session_state[
                "_wfz_cash_office_search_last_trigger_id"
            ] = candidate_command_id
        _set_cash_office_search_feedback(
            tone="error",
            title="现场终端拒绝了这条命令",
            message=str(error),
        )
        st.session_state["_wfz_cash_office_search_draft_status"] = "rejected"
        if can_deduplicate:
            st.rerun()
        return

    command_id = command["command_id"]
    st.session_state["_wfz_cash_office_search_last_trigger_id"] = command_id
    st.session_state["_wfz_cash_office_search_last_command_id"] = command_id
    if command["action"] in _CASH_OFFICE_SEARCH_UI_ACTIONS:
        st.session_state["_wfz_cash_office_search_draft_status"] = "preserve"
        if command["action"] == "go_back":
            _go_back_one_cash_game_step("investigation")
            return
        if command["action"] == "rename_player":
            st.session_state["_wfz_cash_game_overlay"] = "rename"
            st.rerun()
            return
        if command["action"] == "restart_game":
            st.session_state["_wfz_cash_game_overlay"] = "reset"
            st.rerun()
            return
        st.session_state.pop("_wfz_cash_game_overlay", None)
        _switch_page("home")
        return

    if command["action"] == _CASH_OFFICE_SEARCH_KEEPSAKE_ACTION:
        mentor = mentor_for_step(4)
        pending = normalise_keepsake_ids(
            st.session_state.get("cash_game_pending_keepsakes")
        )
        if (
            mentor.keepsake_id not in _cash_game_owned_keepsakes()
            and mentor.keepsake_id not in pending
        ):
            st.session_state["cash_game_pending_keepsakes"] = [
                *pending,
                mentor.keepsake_id,
            ]
        _set_cash_office_search_feedback(
            tone="success",
            title=f"物品栏新增｜{mentor.keepsake_name}",
            message=(
                "你检查了奖杯最不显眼的底座。真正的搜查，"
                "往往从第一次判断结束之后才开始。"
            ),
        )
        st.session_state["_wfz_cash_office_search_draft_status"] = "accepted"
        st.rerun()
        return

    documents = evidence_case.get("documents", [])
    documents_by_id = (
        {
            str(document["document_id"]): document
            for document in documents
            if isinstance(document, Mapping)
            and isinstance(document.get("document_id"), str)
        }
        if isinstance(documents, list)
        else {}
    )
    discovered_ids = [
        document_id
        for document_id in st.session_state.get(
            "cash_discovered_document_ids", []
        )
        if document_id in documents_by_id
    ]

    if command["action"] == "finish_search":
        if len(discovered_ids) != len(documents_by_id):
            _set_cash_office_search_feedback(
                tone="warning",
                title="证物袋尚未封装完整",
                message=(
                    "现场仍有未核验的位置。"
                    "不要只拿最像证据的文件就离开。"
                ),
            )
            st.session_state[
                "_wfz_cash_office_search_draft_status"
            ] = "rejected"
            st.rerun()
            return
        st.session_state["_wfz_cash_office_search_draft_status"] = "accepted"
        _queue_cash_game_keepsake_reward(4, "reading")
        return

    location_id = command["location_id"]
    location_spec = next(
        spec
        for spec in _CASH_OFFICE_SEARCH_LOCATION_SPECS
        if spec["id"] == location_id
    )
    searched_location_ids = list(
        st.session_state.get(
            "_wfz_cash_office_search_searched_location_ids", []
        )
    )
    if location_id in searched_location_ids:
        _set_cash_office_search_feedback(
            tone="info",
            title="这个位置已经核验",
            message=(
                "现场记录没有重复计数。继续检查尚未搜查的物件。"
            ),
        )
        st.session_state["_wfz_cash_office_search_draft_status"] = "accepted"
        st.rerun()
        return

    searched_location_ids.append(location_id)
    st.session_state[
        "_wfz_cash_office_search_searched_location_ids"
    ] = searched_location_ids
    st.session_state["cash_office_search_revision"] = min(
        revision + 1, 1_000_000
    )
    document_id = location_spec.get("document_id")
    if isinstance(document_id, str) and document_id in documents_by_id:
        if document_id not in discovered_ids:
            discovered_ids.append(document_id)
        st.session_state["cash_discovered_document_ids"] = discovered_ids
        document = documents_by_id[document_id]
        _set_cash_office_search_feedback(
            tone="success",
            title="一份材料已进入证物袋",
            message="先封装，不急着下结论；下一幕再逐页深读。",
            reveal={
                "location_id": location_id,
                "outcome": "collected",
                "title": str(document.get("title", "材料已封装"))[:150],
                "message": (
                    "位置、来源和文件名称已登记。"
                    "搜到材料不等于完成判断。"
                ),
            },
        )
    else:
        _set_cash_office_search_feedback(
            tone="warning",
            title="高拟真干扰项｜不构成证据",
            message=(
                "外观、语气和位置只能吸引注意，"
                "不能替代日期、签章和来源。"
            ),
            reveal={
                "location_id": location_id,
                "outcome": "decoy",
                "title": f"{location_spec['label']}很显眼，但证明力为零",
                "message": (
                    "它没有可核验的日期、金额、签章或独立来源。"
                ),
            },
        )
    st.session_state["_wfz_cash_office_search_draft_status"] = "accepted"
    st.rerun()


def _render_cash_investigation_node(player_name: str) -> None:
    """Render Stage 4 as one server-authoritative spatial search scene."""
    attempt_index = int(
        st.session_state.get("cash_evidence_attempt_index", 0)
    )
    evidence_case = build_cash_evidence_case(attempt_index)
    question_id = f"cash-office-search:{evidence_case['case_id']}"
    _initialise_cash_office_search_scene(evidence_case, question_id)

    returned_feedback = st.session_state.pop(
        "cash_cross_check_feedback",
        st.session_state.pop("cash_evidence_feedback", None),
    )
    if isinstance(returned_feedback, str) and not st.session_state.get(
        "_wfz_cash_office_search_feedback"
    ):
        _set_cash_office_search_feedback(
            tone="warning",
            title="复核意见已带回现场",
            message=returned_feedback,
        )

    state = _cash_office_search_public_state(evidence_case, player_name)
    with st.container(key="cash_office_search_scene_v2"):
        try:
            result = render_cash_office_search(
                state=state,
                question_id=question_id,
                revision=int(
                    st.session_state.get("cash_office_search_revision", 0)
                ),
                key=f"wfz_cash_office_search_{evidence_case['case_id']}",
                on_command_change=lambda: None,
            )
        except (ValueError, st.errors.StreamlitAPIException) as error:
            if "is not registered" not in str(error):
                raise
            return

    raw_command = getattr(result, "command", None)
    if raw_command is None and isinstance(result, Mapping):
        raw_command = result.get("command")
    if raw_command is not None:
        _process_cash_office_search_command(
            evidence_case,
            question_id=question_id,
            raw_command=raw_command,
        )


def _render_cash_reading_node_legacy(player_name: str) -> None:
    """Make the player read every found document before cross-checking it."""
    _show_cash_visual_stage(
        5,
        "字缝里的时间",
        "把文件当作可翻阅的证物：找日期、金额、签章、来源和限制条件。",
        scene_label="DOCUMENT LAB",
    )
    attempt_index = int(
        st.session_state.get("cash_evidence_attempt_index", 0)
    )
    evidence_case = build_cash_evidence_case(attempt_index)
    with st.container(border=True):
        st.markdown(f"#### 调查员 {escape(player_name)}，卷宗已经摊开")
        st.write(
            "不要只看文件标题。逐页寻找合同编号、验收日期、付款期限、"
            "年末未收金额、是否逾期、期后到账日期，以及证据来自公司内部、"
            "客户还是银行。"
        )
        st.caption(
            f"动态卷宗第 {evidence_case['attempt_number']} 版｜"
            f"信息截止日：{evidence_case['reporting_date'].isoformat()}"
        )
    _show_cash_evidence_documents(evidence_case)
    st.info(
        "下一幕不会问你记住了几行字，而会检查你能否把“年末已经知道”"
        "和“年后才出现”分开。"
    )
    if st.button(
        "完成研读｜进入报告期末交叉核验",
        type="primary",
        width="stretch",
        key="finish_cash_document_reading",
    ):
        _queue_cash_game_keepsake_reward(5, "cross_check")


def _render_cash_cross_check_node_legacy(player_name: str) -> None:
    """Check whether the player can respect the report-date boundary."""
    _show_cash_visual_stage(
        6,
        "关掉事后诸葛亮",
        "把报告期末已经发生的事实，与年后才出现的证据分回各自的时间。",
        scene_label="TIME BOUNDARY",
    )
    attempt_index = int(
        st.session_state.get("cash_evidence_attempt_index", 0)
    )
    evidence_case = build_cash_evidence_case(attempt_index)
    task = build_cash_cross_check_task(evidence_case)
    feedback = st.session_state.pop("cash_cross_check_feedback", None)
    if isinstance(feedback, str):
        st.warning(feedback)

    with st.form(task["task_id"], border=True):
        st.caption("06 · REPORTING-DATE CROSS-CHECK")
        st.markdown(f"#### {escape(player_name)}，先关掉“事后诸葛亮”")
        st.write(task["prompt"])
        st.caption("点亮恰好三张能够成立的证据卡")
        selected_options: list[str] = []
        option_columns = st.columns(2)
        for option_index, option in enumerate(task["options"]):
            with option_columns[option_index % 2]:
                if st.checkbox(
                    option,
                    key=f"cross_check_card_{task['task_id']}_{option_index}",
                ):
                    selected_options.append(option)
        submitted = st.form_submit_button(
            "提交交叉核验",
            type="primary",
            width="stretch",
        )

    if not submitted:
        return
    if len(selected_options) != 3:
        st.warning("请选出恰好3条表述；空白或少选不会扣除机会。")
        return
    if set(selected_options) == set(task["correct_options"]):
        st.session_state["cash_cross_check_explanation"] = task[
            "explanation"
        ]
        _queue_cash_game_keepsake_reward(6, "evidence")
        return

    st.session_state["cash_evidence_attempt_index"] = attempt_index + 1
    st.session_state["cash_discovered_document_ids"] = []
    st.session_state["cash_cross_check_feedback"] = (
        "你把线索、事实或期后证据中的至少一项放错了时间。没有扣除"
        "生命，但卷宗已经更换；请回到办公室重新搜查，不能背上一版。"
    )
    _advance_game("investigation")


def _render_cash_evidence_node_legacy(player_name: str) -> None:
    """Render the exact evidence-chain check on its own page."""
    _show_cash_visual_stage(
        7,
        "让四环证据闭合",
        "只留下能共同解释利润与现金时间差的四份材料；多选不是谨慎。",
        scene_label="EVIDENCE BOARD",
    )
    evidence_completed = (
        st.session_state.get("cash_case_stage") == "evidence_completed"
    )
    attempt_index = int(
        st.session_state.get("cash_evidence_attempt_index", 0)
    )
    evidence_case = build_cash_evidence_case(attempt_index)

    cross_check_explanation = str(
        st.session_state.get("cash_cross_check_explanation", "")
    )
    if cross_check_explanation and not evidence_completed:
        st.success("06 现场通过｜你没有把期后回款倒流成年末现金。")
        st.caption(cross_check_explanation)

    with st.container(border=True):
        st.markdown(f"#### 调查员 {escape(player_name)}，请提交证据链")
        st.write(
            "重新打开必要材料，并选择恰好四份能够共同解释利润与现金"
            "时间差的文件。标题像证据不代表内容一定有效；看起来不起眼"
            "的材料也可能补上关键时间边界。"
        )
        st.caption(
            f"动态卷宗第 {evidence_case['attempt_number']} 版｜答错不扣"
            "生命，但客户、金额、付款期限和材料顺序都会更换。"
        )
    option_labels = _show_cash_evidence_documents(evidence_case)

    feedback = st.session_state.pop("cash_evidence_feedback", None)
    if isinstance(feedback, str):
        st.warning(feedback)

    if not evidence_completed:
        with st.form(
            key=f"cash_evidence_form_{evidence_case['case_id']}",
            border=True,
        ):
            st.markdown("#### 提交你的证据链")
            st.write(evidence_case["question"])
            st.caption("点击材料卡，把恰好四份送上证据板")
            selected_labels: list[str] = []
            label_columns = st.columns(2)
            for label_index, label in enumerate(option_labels):
                with label_columns[label_index % 2]:
                    if st.checkbox(
                        label,
                        key=(
                            "cash_evidence_card_"
                            f"{evidence_case['case_id']}_{label_index}"
                        ),
                    ):
                        selected_labels.append(label)
            evidence_submitted = st.form_submit_button(
                "提交证据链",
                type="primary",
                width="stretch",
            )

        if evidence_submitted:
            if len(selected_labels) != 4:
                st.warning("证据链必须包含恰好4份材料。请继续搜索和取舍。")
                return
            selected_ids = [
                option_labels[label] for label in selected_labels
            ]
            evaluation = evaluate_cash_evidence_selection(
                evidence_case,
                selected_ids,
            )
            if evaluation["is_correct"]:
                st.session_state["cash_case_stage"] = "evidence_completed"
                st.session_state["cash_evidence_explanation"] = evidence_case[
                    "explanation"
                ]
                st.rerun()
            else:
                st.session_state["cash_evidence_attempt_index"] = (
                    attempt_index + 1
                )
                st.session_state["cash_discovered_document_ids"] = []
                st.session_state.pop("cash_cross_check_explanation", None)
                st.session_state["cash_evidence_feedback"] = (
                    f"{evaluation['feedback']} 没有扣除生命；办公室卷宗已经"
                    "更换。请返回搜查，不能沿用上一轮的文件编号。"
                )
                _advance_game("investigation")
        return

    st.success("07 现场通过｜你已经把线索整理成一条可相互核验的证据链。")
    explanation = str(
        st.session_state.get("cash_evidence_explanation", "")
    )
    if explanation:
        with st.container(border=True):
            st.markdown("#### 审查官证据复盘")
            st.write(explanation)
            st.caption(
                "结论边界：本卷宗能够解释这一项业务的时间差，不能据此"
                "推断其他客户、其他期间或整家公司的现金质量。"
            )
    st.info(
        "证据已经找齐，但研究工作还没有结束。正式答辩不会重复问你"
        "哪四份文件，而会换成新的公司情境，检查你能否形成结论、守住"
        "边界，并提出下一步核验行动。"
    )
    if st.button(
        "进入审查委员会｜开始三轮结论答辩",
        type="primary",
        width="stretch",
        key="start_cash_defense",
    ):
        st.session_state["cash_defense_lives"] = 3
        st.session_state["cash_defense_round_index"] = 0
        st.session_state["cash_defense_attempt_index"] = 0
        st.session_state["cash_defense_completed_explanations"] = []
        st.session_state.pop("cash_defense_feedback", None)
        _queue_cash_game_keepsake_reward(7, "defense")


_CASH_EVIDENCE_LAB_VERSION = 1
_CASH_EVIDENCE_LAB_COMMAND_ID_PATTERN = re.compile(
    r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}\Z"
)
_CASH_EVIDENCE_LAB_COMMON_FIELDS = frozenset(
    {"schema_version", "command_id", "task_id", "revision", "action"}
)
_CASH_EVIDENCE_LAB_UI_ACTIONS = frozenset(
    {"go_back", "rename_player", "restart_game", "exit_game"}
)
_CASH_EVIDENCE_LAB_KEEPSAKE_ACTION = "discover_keepsake"
_CASH_EVIDENCE_LAB_PHASE_STAGES = {
    "reading": "reading",
    "classification": "cross_check",
    "chain": "evidence",
}
_CASH_EVIDENCE_LAB_PHASE_STEPS = {
    "reading": 5,
    "classification": 6,
    "chain": 7,
}


def _clear_cash_evidence_lab_scene_state() -> None:
    """Clear only the shared Stage 5--7 component checkpoint."""
    for key in list(st.session_state):
        if str(key).startswith(
            ("cash_evidence_lab_", "_wfz_cash_evidence_lab_")
        ):
            st.session_state.pop(key, None)


def _initialise_cash_evidence_lab_scene(
    task: Mapping[str, object],
    *,
    current_stage: str,
) -> None:
    """Migrate old checkbox stages and align one authoritative lab phase."""
    task_id = str(task["task_id"])
    version_matches = (
        int(st.session_state.get("cash_evidence_lab_version", 0))
        == _CASH_EVIDENCE_LAB_VERSION
    )
    task_matches = (
        st.session_state.get("cash_evidence_lab_task_id") == task_id
    )
    if not version_matches or not task_matches:
        _clear_cash_evidence_lab_scene_state()
        st.session_state["cash_evidence_lab_version"] = (
            _CASH_EVIDENCE_LAB_VERSION
        )
        st.session_state["cash_evidence_lab_task_id"] = task_id
        st.session_state["cash_evidence_lab_revision"] = 0
        st.session_state["cash_evidence_lab_phase"] = "reading"
        st.session_state["cash_evidence_lab_reading_viewed_ids"] = []
        st.session_state["cash_evidence_lab_reading_accepted_ids"] = []
        st.session_state["cash_evidence_lab_classification_accepted"] = {}
        st.session_state["cash_evidence_lab_chain_accepted"] = {}
        # Former checkbox checkpoints must not bypass the new reading,
        # classification and evidence-linking interactions.
        if current_stage in {
            "cross_check",
            "evidence",
            "evidence_completed",
        }:
            st.session_state["cash_case_stage"] = "reading"
        return

    phase = st.session_state.get("cash_evidence_lab_phase")
    if phase not in _CASH_EVIDENCE_LAB_PHASE_STAGES:
        phase = "reading"
        st.session_state["cash_evidence_lab_phase"] = phase
    st.session_state.setdefault("cash_evidence_lab_revision", 0)
    st.session_state.setdefault(
        "cash_evidence_lab_reading_viewed_ids", []
    )
    st.session_state.setdefault(
        "cash_evidence_lab_reading_accepted_ids", []
    )
    st.session_state.setdefault(
        "cash_evidence_lab_classification_accepted", {}
    )
    st.session_state.setdefault("cash_evidence_lab_chain_accepted", {})

    chain = task.get("chain", {})
    claims = chain.get("claims", []) if isinstance(chain, Mapping) else []
    accepted_links = st.session_state.get(
        "cash_evidence_lab_chain_accepted", {}
    )
    chain_is_complete = (
        isinstance(accepted_links, Mapping)
        and isinstance(claims, list)
        and bool(claims)
        and len(accepted_links) == len(claims)
    )
    expected_stage = _CASH_EVIDENCE_LAB_PHASE_STAGES[str(phase)]
    if (
        str(phase) == "chain"
        and chain_is_complete
        and not (
            st.session_state.get("cash_evidence_lab_review_from_defense")
            or st.session_state.get(
                "_wfz_cash_evidence_lab_review_from_defense"
            )
        )
    ):
        expected_stage = "evidence_completed"
    if current_stage != expected_stage:
        st.session_state["cash_case_stage"] = expected_stage


def _normalise_cash_evidence_lab_control_command(
    raw_command: object,
    *,
    task_id: str,
    revision: int,
) -> dict[str, object]:
    """Strictly accept only common-envelope lab toolbar commands."""
    if not isinstance(raw_command, Mapping):
        raise ValueError("证据实验室控制命令必须是对象。")
    if set(raw_command) != set(_CASH_EVIDENCE_LAB_COMMON_FIELDS):
        raise ValueError("证据实验室控制命令字段不完整或包含额外字段。")
    schema_version = raw_command.get("schema_version")
    if (
        not isinstance(schema_version, int)
        or isinstance(schema_version, bool)
        or schema_version != 1
    ):
        raise ValueError("证据实验室控制命令schema_version不受支持。")
    command_id = raw_command.get("command_id")
    if (
        not isinstance(command_id, str)
        or not _CASH_EVIDENCE_LAB_COMMAND_ID_PATTERN.fullmatch(command_id)
    ):
        raise ValueError("证据实验室控制命令command_id格式无效。")
    if raw_command.get("task_id") != task_id:
        raise ValueError("证据实验室控制命令task_id与当前卷宗不一致。")
    raw_revision = raw_command.get("revision")
    if (
        not isinstance(raw_revision, int)
        or isinstance(raw_revision, bool)
        or raw_revision != revision
    ):
        raise ValueError("证据实验室控制命令revision已经过期。")
    action = raw_command.get("action")
    if action not in (
        _CASH_EVIDENCE_LAB_UI_ACTIONS
        | {_CASH_EVIDENCE_LAB_KEEPSAKE_ACTION}
    ):
        raise ValueError("证据实验室控制命令action不受支持。")
    return {
        "schema_version": 1,
        "command_id": command_id,
        "task_id": task_id,
        "revision": revision,
        "action": action,
    }


def _set_cash_evidence_lab_feedback(
    *, tone: str, title: str, message: str
) -> None:
    st.session_state["_wfz_cash_evidence_lab_feedback"] = {
        "tone": tone,
        "title": title,
        "message": message,
    }


def _cash_evidence_lab_public_state(
    task: Mapping[str, object],
    *,
    player_name: str,
) -> dict[str, object]:
    """Expose only the answer-free task and server-confirmed progress."""
    phase = str(st.session_state.get("cash_evidence_lab_phase", "reading"))
    if phase not in _CASH_EVIDENCE_LAB_PHASE_STEPS:
        phase = "reading"
    mentor = mentor_for_step(_CASH_EVIDENCE_LAB_PHASE_STEPS[phase])
    known_keepsakes = set(_cash_game_owned_keepsakes()) | set(
        normalise_keepsake_ids(
            st.session_state.get("cash_game_pending_keepsakes")
        )
    )
    state: dict[str, object] = {
        "phase": phase,
        "player_name": player_name,
        "task": dict(task),
        "progress": {
            "viewed_document_ids": list(
                st.session_state.get(
                    "cash_evidence_lab_reading_viewed_ids", []
                )
            ),
            "accepted_field_ids": list(
                st.session_state.get(
                    "cash_evidence_lab_reading_accepted_ids", []
                )
            ),
            "accepted_placements": dict(
                st.session_state.get(
                    "cash_evidence_lab_classification_accepted", {}
                )
            ),
            "accepted_links": dict(
                st.session_state.get(
                    "cash_evidence_lab_chain_accepted", {}
                )
            ),
        },
        "acknowledged_command_id": st.session_state.get(
            "_wfz_cash_evidence_lab_last_command_id", ""
        ),
        "npc": {
            "name": mentor.name,
            "role": mentor.role,
            "line": mentor.reminder,
            "image_url": f"/app/static/cash-game-mentor-{mentor.step:02d}.png",
        },
        "keepsake_discovered": mentor.keepsake_id in known_keepsakes,
    }
    evaluation = st.session_state.get("_wfz_cash_evidence_lab_evaluation")
    if isinstance(evaluation, Mapping):
        state["evaluation"] = dict(evaluation)
    feedback = st.session_state.get("_wfz_cash_evidence_lab_feedback")
    if isinstance(feedback, Mapping):
        state["feedback"] = dict(feedback)
    return state


def _merge_cash_evidence_lab_evaluation(
    evaluation: Mapping[str, object],
    *,
    task: Mapping[str, object],
) -> None:
    """Persist only IDs that the server evaluator explicitly accepted."""
    phase = str(evaluation["phase"])
    accepted = {
        value
        for value in evaluation.get("accepted", [])
        if isinstance(value, str)
    }
    clean_payload = evaluation.get("clean_payload", {})
    if not isinstance(clean_payload, Mapping):
        clean_payload = {}
    if phase == "reading":
        reading = task.get("reading", {})
        documents = (
            reading.get("documents", [])
            if isinstance(reading, Mapping)
            else []
        )
        fields = (
            reading.get("field_options", [])
            if isinstance(reading, Mapping)
            else []
        )
        viewed = clean_payload.get("viewed_document_ids", [])
        old_viewed = set(
            st.session_state.get(
                "cash_evidence_lab_reading_viewed_ids", []
            )
        )
        submitted_viewed = set(viewed) if isinstance(viewed, list) else set()
        st.session_state["cash_evidence_lab_reading_viewed_ids"] = [
            str(document["document_id"])
            for document in documents
            if isinstance(document, Mapping)
            and document.get("document_id") in old_viewed | submitted_viewed
        ]
        old_accepted = set(
            st.session_state.get(
                "cash_evidence_lab_reading_accepted_ids", []
            )
        )
        st.session_state["cash_evidence_lab_reading_accepted_ids"] = [
            str(field["field_id"])
            for field in fields
            if isinstance(field, Mapping)
            and field.get("field_id") in old_accepted | accepted
        ]
        return
    if phase == "classification":
        placements = clean_payload.get("placements", {})
        existing = dict(
            st.session_state.get(
                "cash_evidence_lab_classification_accepted", {}
            )
        )
        if isinstance(placements, Mapping):
            existing.update(
                {
                    item_id: class_id
                    for item_id, class_id in placements.items()
                    if item_id in accepted
                    and isinstance(item_id, str)
                    and isinstance(class_id, str)
                }
            )
        st.session_state["cash_evidence_lab_classification_accepted"] = (
            existing
        )
        return
    links = clean_payload.get("links", {})
    existing_links = dict(
        st.session_state.get("cash_evidence_lab_chain_accepted", {})
    )
    if isinstance(links, Mapping):
        existing_links.update(
            {
                claim_id: document_id
                for claim_id, document_id in links.items()
                if claim_id in accepted
                and isinstance(claim_id, str)
                and isinstance(document_id, str)
            }
        )
    st.session_state["cash_evidence_lab_chain_accepted"] = existing_links


def _initialise_cash_defense_after_evidence() -> None:
    st.session_state.pop("cash_evidence_lab_review_from_defense", None)
    st.session_state.pop("_wfz_cash_evidence_lab_review_from_defense", None)
    for key in list(st.session_state):
        if str(key).startswith(
            ("cash_defense_committee_", "_wfz_cash_defense_committee_")
        ):
            st.session_state.pop(key, None)
    st.session_state["cash_defense_committee_version"] = 1
    st.session_state["cash_defense_committee_revision"] = 0
    st.session_state["cash_defense_committee_accepted_placements"] = {}
    st.session_state["cash_defense_lives"] = 3
    st.session_state["cash_defense_round_index"] = 0
    st.session_state["cash_defense_attempt_index"] = 0
    st.session_state["cash_defense_completed_explanations"] = []
    st.session_state.pop("cash_defense_feedback", None)


def _process_cash_evidence_lab_command(
    evidence_case: Mapping[str, object],
    task: Mapping[str, object],
    raw_command: object,
) -> None:
    """Validate and apply one Stage 5--7 component command."""
    candidate_command_id = (
        raw_command.get("command_id")
        if isinstance(raw_command, Mapping)
        else None
    )
    if (
        isinstance(candidate_command_id, str)
        and candidate_command_id
        == st.session_state.get("_wfz_cash_evidence_lab_last_trigger_id")
    ):
        return

    revision = int(st.session_state.get("cash_evidence_lab_revision", 0))
    task_id = str(task["task_id"])
    raw_action = (
        raw_command.get("action")
        if isinstance(raw_command, Mapping)
        else None
    )
    control_actions = _CASH_EVIDENCE_LAB_UI_ACTIONS | {
        _CASH_EVIDENCE_LAB_KEEPSAKE_ACTION
    }
    try:
        if raw_action in control_actions:
            command = _normalise_cash_evidence_lab_control_command(
                raw_command,
                task_id=task_id,
                revision=revision,
            )
        else:
            command = normalise_cash_evidence_lab_command(
                evidence_case, raw_command, revision  # type: ignore[arg-type]
            )
            phase = str(
                st.session_state.get("cash_evidence_lab_phase", "reading")
            )
            expected_action = {
                "reading": "submit_reading",
                "classification": "submit_classification",
                "chain": "submit_chain",
            }.get(phase)
            if command["action"] != expected_action:
                raise ValueError("这条提交命令不属于当前证据实验室阶段。")
    except ValueError as error:
        can_acknowledge = isinstance(candidate_command_id, str) and bool(
            _CASH_EVIDENCE_LAB_COMMAND_ID_PATTERN.fullmatch(
                candidate_command_id
            )
        )
        if can_acknowledge:
            st.session_state[
                "_wfz_cash_evidence_lab_last_trigger_id"
            ] = candidate_command_id
            st.session_state[
                "_wfz_cash_evidence_lab_last_command_id"
            ] = candidate_command_id
            st.session_state.pop(
                "_wfz_cash_evidence_lab_evaluation", None
            )
        _set_cash_evidence_lab_feedback(
            tone="error",
            title="证据实验室拒绝了这条命令",
            message=str(error),
        )
        if can_acknowledge:
            st.rerun()
        return

    command_id = str(command["command_id"])
    action = str(command["action"])
    st.session_state["_wfz_cash_evidence_lab_last_trigger_id"] = command_id
    st.session_state["_wfz_cash_evidence_lab_last_command_id"] = command_id

    if action in _CASH_EVIDENCE_LAB_UI_ACTIONS:
        st.session_state.pop("_wfz_cash_evidence_lab_evaluation", None)
        if action == "go_back":
            _go_back_one_cash_game_step(
                str(st.session_state.get("cash_case_stage", "reading"))
            )
            return
        if action == "rename_player":
            st.session_state["_wfz_cash_game_overlay"] = "rename"
            st.rerun()
            return
        if action == "restart_game":
            st.session_state["_wfz_cash_game_overlay"] = "reset"
            st.rerun()
            return
        st.session_state.pop("_wfz_cash_game_overlay", None)
        _switch_page("home")
        return

    if action == _CASH_EVIDENCE_LAB_KEEPSAKE_ACTION:
        st.session_state.pop("_wfz_cash_evidence_lab_evaluation", None)
        phase = str(
            st.session_state.get("cash_evidence_lab_phase", "reading")
        )
        step = _CASH_EVIDENCE_LAB_PHASE_STEPS.get(phase, 5)
        mentor = mentor_for_step(step)
        pending = normalise_keepsake_ids(
            st.session_state.get("cash_game_pending_keepsakes")
        )
        if (
            mentor.keepsake_id not in _cash_game_owned_keepsakes()
            and mentor.keepsake_id not in pending
        ):
            st.session_state["cash_game_pending_keepsakes"] = [
                *pending,
                mentor.keepsake_id,
            ]
        _set_cash_evidence_lab_feedback(
            tone="success",
            title=f"物品栏新增｜{mentor.keepsake_name}",
            message=(
                "你没有把完成任务当成结束，而是又检查了一次场景边缘。"
            ),
        )
        st.rerun()
        return

    phase = str(st.session_state.get("cash_evidence_lab_phase", "reading"))
    evaluator = {
        "reading": evaluate_cash_evidence_reading,
        "classification": evaluate_cash_evidence_classification,
        "chain": evaluate_cash_evidence_chain,
    }[phase]
    evaluation = evaluator(
        evidence_case, raw_command, revision  # type: ignore[arg-type]
    )
    _merge_cash_evidence_lab_evaluation(evaluation, task=task)
    st.session_state["_wfz_cash_evidence_lab_evaluation"] = {
        **evaluation,
        "command_id": command_id,
    }
    st.session_state["cash_evidence_lab_revision"] = min(
        revision + 1, 1_000_000
    )
    complete = bool(evaluation["complete"])
    _set_cash_evidence_lab_feedback(
        tone="success" if complete else "warning",
        title=(
            "核验通过｜下一间实验室已解锁"
            if complete
            else "正确工作已锁定｜只退回有问题的部分"
        ),
        message=str(evaluation["feedback"]),
    )
    if not complete:
        st.rerun()
        return

    if phase == "reading":
        st.session_state["cash_evidence_lab_phase"] = "classification"
        _queue_cash_game_keepsake_reward(5, "cross_check")
        return
    if phase == "classification":
        st.session_state["cash_evidence_lab_phase"] = "chain"
        st.session_state["cash_cross_check_explanation"] = str(
            evaluation["feedback"]
        )
        _queue_cash_game_keepsake_reward(6, "evidence")
        return

    st.session_state["cash_case_stage"] = "evidence_completed"
    st.session_state["cash_evidence_explanation"] = str(
        evidence_case.get("explanation", evaluation["feedback"])
    )
    durable_review_return = bool(
        st.session_state.pop(
            "cash_evidence_lab_review_from_defense", False
        )
    )
    legacy_review_return = bool(
        st.session_state.pop(
            "_wfz_cash_evidence_lab_review_from_defense", False
        )
    )
    returned_from_defense = durable_review_return or legacy_review_return
    if not returned_from_defense:
        _initialise_cash_defense_after_evidence()
    _queue_cash_game_keepsake_reward(7, "defense")


def _render_cash_evidence_lab_node(player_name: str) -> None:
    """Render Stages 5--7 as one continuous server-verified lab."""
    attempt_index = int(
        st.session_state.get("cash_evidence_attempt_index", 0)
    )
    evidence_case = build_cash_evidence_case(attempt_index)
    task = build_cash_evidence_lab_public_task(evidence_case)
    task_documents = task.get("reading", {})
    task_documents = (
        task_documents.get("documents", [])
        if isinstance(task_documents, Mapping)
        else []
    )
    required_document_ids = {
        str(document["document_id"])
        for document in task_documents
        if isinstance(document, Mapping)
    }
    discovered_document_ids = set(
        st.session_state.get("cash_discovered_document_ids", [])
    )
    if discovered_document_ids != required_document_ids:
        st.session_state["cash_case_stage"] = "investigation"
        _set_cash_office_search_feedback(
            tone="warning",
            title="证物袋不完整｜已返回办公室",
            message="证据实验室只接收完成空间搜查后的六份原始材料。",
        )
        st.rerun()

    current_stage = str(st.session_state.get("cash_case_stage", "reading"))
    _initialise_cash_evidence_lab_scene(task, current_stage=current_stage)
    current_stage = str(st.session_state.get("cash_case_stage", "reading"))
    accepted_links = st.session_state.get(
        "cash_evidence_lab_chain_accepted", {}
    )
    chain = task.get("chain", {})
    claims = chain.get("claims", []) if isinstance(chain, Mapping) else []
    if (
        current_stage == "evidence_completed"
        and not (
            st.session_state.get("cash_evidence_lab_review_from_defense")
            or st.session_state.get(
                "_wfz_cash_evidence_lab_review_from_defense"
            )
        )
        and isinstance(accepted_links, Mapping)
        and isinstance(claims, list)
        and len(accepted_links) == len(claims)
    ):
        _initialise_cash_defense_after_evidence()
        _queue_cash_game_keepsake_reward(7, "defense")
        return

    state = _cash_evidence_lab_public_state(task, player_name=player_name)
    with st.container(key="cash_evidence_lab_scene"):
        try:
            result = render_cash_evidence_lab(
                state=state,
                task_id=str(task["task_id"]),
                revision=int(
                    st.session_state.get("cash_evidence_lab_revision", 0)
                ),
                draft_storage_key=(
                    f"wfz.cash-evidence-lab.v1:{task['task_id']}"
                ),
                key=f"wfz_cash_evidence_lab_{task['case_id']}",
                on_command_change=lambda: None,
            )
        except (ValueError, st.errors.StreamlitAPIException) as error:
            if "is not registered" not in str(error):
                raise
            return

    raw_command = getattr(result, "command", None)
    if raw_command is None and isinstance(result, Mapping):
        raw_command = result.get("command")
    if raw_command is not None:
        _process_cash_evidence_lab_command(
            evidence_case,
            task,
            raw_command,
        )


def _render_cash_reading_node(player_name: str) -> None:
    _render_cash_evidence_lab_node(player_name)


def _render_cash_cross_check_node(player_name: str) -> None:
    _render_cash_evidence_lab_node(player_name)


def _render_cash_evidence_node(player_name: str) -> None:
    _render_cash_evidence_lab_node(player_name)


def _render_cash_mentor_council_legacy(player_name: str) -> None:
    """Exchange discovered keepsakes for optional, role-specific final hints."""
    owned = set(_cash_game_owned_keepsakes())
    used = set(
        normalise_keepsake_ids(st.session_state.get("cash_game_used_hints"))
    ) & owned
    st.session_state["cash_game_used_hints"] = normalise_keepsake_ids(
        list(used)
    )
    available = [
        mentor
        for mentor in CASH_GAME_MENTORS
        if mentor.keepsake_id in owned and mentor.keepsake_id not in used
    ]
    st.html(
        f"""
        <section class="wfz-mentor-council-intro" aria-label="九席联合复核会">
            <div>
                <small>FINAL COUNCIL · NINE DISCIPLINES</small>
                <h2>{escape(player_name)}，九席已经到齐。</h2>
                <p>最后一项任务会重新调用前面学过的时间、来源、因果、边界与反证。
                   你可以不用任何提示直接出发，也可以把找到的信物交还给主人，
                   换取一条只属于其专业位置的思考方法。</p>
            </div>
            <span>{len(owned)} 件已发现 · {len(used)} 件已交付</span>
        </section>
        """
    )

    feedback = st.session_state.pop("cash_game_council_feedback", None)
    if isinstance(feedback, str):
        level, _, message = feedback.partition("|")
        if level == "success":
            st.success(message)
        else:
            st.warning(message)

    selected_keepsake_id = ""
    if available:
        label_to_id = {
            f"{mentor.keepsake_mark} {mentor.keepsake_name}": mentor.keepsake_id
            for mentor in available
        }
        selected_label = st.selectbox(
            "从信物栏取出一件信物",
            options=list(label_to_id),
            index=None,
            placeholder="先选择信物，再把它交给九席中的一人",
            key=f"cash_game_council_token_{len(used)}",
            help=(
                "电脑端选择信物后点击角色下方的交付箭头；手机端直接触屏"
                "选择。只有交给正确角色，信物才会被使用。"
            ),
        )
        if selected_label is not None:
            selected_keepsake_id = label_to_id[selected_label]
    elif owned:
        st.info("已发现的信物都已完成交付；所有对应思考提醒均已解锁。")
    else:
        st.warning(
            "你的信物栏仍是空的。通过关卡不等于看见了关卡里的一切；"
            "你仍可不使用提示，直接接受最终调查。"
        )

    council_columns = st.columns(3)
    for index, mentor in enumerate(CASH_GAME_MENTORS):
        mentor_image = f"/app/static/cash-game-mentor-{mentor.step:02d}.png"
        has_used_hint = mentor.keepsake_id in used
        with council_columns[index % 3]:
            st.html(
                f"""
                <article class="wfz-council-mentor">
                    <div class="wfz-council-mentor-portrait"
                         style="background-image:url('{mentor_image}');
                                background-size:cover;background-position:center;"></div>
                    <div class="wfz-council-mentor-copy">
                        <small>席位 {mentor.step:02d} · {escape(mentor.role)}</small>
                        <strong>{escape(mentor.name)}</strong>
                        <span>{escape(mentor.capability)}</span>
                    </div>
                </article>
                """
            )
            if mentor.step == 9:
                st.button(
                    "主持席｜等待最终裁决",
                    key="cash_council_chair_waiting",
                    disabled=True,
                    width="stretch",
                )
            elif has_used_hint:
                st.button(
                    "已交付｜提醒已解锁",
                    key=f"cash_council_used_{mentor.keepsake_id}",
                    disabled=True,
                    width="stretch",
                )
            else:
                if st.button(
                    f"交给 {mentor.name}　→",
                    key=f"cash_council_give_{mentor.keepsake_id}_{len(used)}",
                    disabled=not selected_keepsake_id,
                    width="stretch",
                ):
                    selected_mentor = MENTOR_BY_KEEPSAKE.get(
                        selected_keepsake_id
                    )
                    if selected_mentor is mentor:
                        st.session_state["cash_game_used_hints"] = (
                            normalise_keepsake_ids([*used, mentor.keepsake_id])
                        )
                        st.session_state["cash_game_council_feedback"] = (
                            "success|信物交付正确。"
                            f"{mentor.name}已经把一条方法写入你的复核席。"
                        )
                    else:
                        st.session_state["cash_game_council_feedback"] = (
                            "warning|这件信物没有被接收。别按人物气场猜，"
                            "请把物件的用途与角色负责的方法对应起来。"
                        )
                    st.rerun()

    if used:
        st.markdown("#### 已解锁的联合复核提醒")
        for mentor in CASH_GAME_MENTORS:
            if mentor.keepsake_id not in used:
                continue
            st.html(
                f"""
                <div class="wfz-council-hint">
                    <strong>{escape(mentor.name)} · {escape(mentor.role)}</strong>
                    <p>{escape(mentor.council_hint)}</p>
                </div>
                """
            )

    st.caption(
        "提示不是标准答案。它只改变你检查问题的角度；最终结论仍需由"
        "公开证据承担。没有找到全部信物，也不会阻止继续。"
    )
    if st.button(
        "结束联合复核｜接受真实历史调查",
        type="primary",
        width="stretch",
        key="open_cash_migration_stage",
    ):
        _advance_game("migration")


_CASH_MENTOR_COUNCIL_TASK_ID = "cash-mentor-council:v1"
_CASH_MENTOR_COUNCIL_COMMAND_ID_PATTERN = re.compile(
    r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}\Z"
)
_CASH_MENTOR_COUNCIL_COMMON_FIELDS = frozenset(
    {"schema_version", "command_id", "task_id", "revision", "action"}
)
_CASH_MENTOR_COUNCIL_UI_ACTIONS = frozenset(
    {
        "continue_investigation",
        "go_back",
        "rename_player",
        "restart_game",
        "exit_game",
    }
)
_CASH_MENTOR_COUNCIL_MENTOR_ID_BY_STEP = {
    mentor.step: f"mentor-{mentor.step:02d}"
    for mentor in CASH_GAME_MENTORS
}
_CASH_MENTOR_COUNCIL_MENTOR_BY_ID = {
    mentor_id: mentor_for_step(step)
    for step, mentor_id in _CASH_MENTOR_COUNCIL_MENTOR_ID_BY_STEP.items()
}


def _cash_mentor_council_state_sets() -> tuple[set[str], set[str]]:
    """Return canonical owned and correctly matched keepsake ids."""
    owned = set(_cash_game_owned_keepsakes())
    used = set(
        normalise_keepsake_ids(st.session_state.get("cash_game_used_hints"))
    ) & owned
    st.session_state["cash_game_used_hints"] = normalise_keepsake_ids(
        list(used)
    )
    return owned, used


def _cash_mentor_council_revision() -> int:
    """Derive a durable revision from accepted one-to-one matches."""
    _, used = _cash_mentor_council_state_sets()
    return len(used)


def _normalise_cash_mentor_council_command(
    raw_command: object,
    *,
    revision: int,
) -> dict[str, object]:
    """Strictly validate one public council command envelope."""
    if not isinstance(raw_command, Mapping):
        raise ValueError("联合复核命令必须是对象。")
    action = raw_command.get("action")
    if action == "submit_match":
        expected_fields = _CASH_MENTOR_COUNCIL_COMMON_FIELDS | {
            "keepsake_id",
            "mentor_id",
        }
    elif action in _CASH_MENTOR_COUNCIL_UI_ACTIONS:
        expected_fields = _CASH_MENTOR_COUNCIL_COMMON_FIELDS
    else:
        raise ValueError("联合复核会不接受这项操作。")
    if set(raw_command) != expected_fields:
        raise ValueError("联合复核命令字段不完整或包含额外字段。")

    schema_version = raw_command.get("schema_version")
    if (
        not isinstance(schema_version, int)
        or isinstance(schema_version, bool)
        or schema_version != 1
    ):
        raise ValueError("联合复核命令schema_version不受支持。")
    command_id = raw_command.get("command_id")
    if (
        not isinstance(command_id, str)
        or not _CASH_MENTOR_COUNCIL_COMMAND_ID_PATTERN.fullmatch(command_id)
    ):
        raise ValueError("联合复核命令command_id格式无效。")
    if raw_command.get("task_id") != _CASH_MENTOR_COUNCIL_TASK_ID:
        raise ValueError("联合复核命令不属于当前会场。")
    command_revision = raw_command.get("revision")
    if (
        not isinstance(command_revision, int)
        or isinstance(command_revision, bool)
        or command_revision != revision
    ):
        raise ValueError("联合复核命令已经过期，请按当前信物栏重新操作。")

    command: dict[str, object] = {
        "schema_version": 1,
        "command_id": command_id,
        "task_id": _CASH_MENTOR_COUNCIL_TASK_ID,
        "revision": revision,
        "action": action,
    }
    if action == "submit_match":
        keepsake_id = raw_command.get("keepsake_id")
        mentor_id = raw_command.get("mentor_id")
        if (
            not isinstance(keepsake_id, str)
            or keepsake_id not in MENTOR_BY_KEEPSAKE
        ):
            raise ValueError("这件信物不属于当前案卷。")
        if (
            not isinstance(mentor_id, str)
            or mentor_id not in _CASH_MENTOR_COUNCIL_MENTOR_BY_ID
        ):
            raise ValueError("这张角色席位不属于当前复核会。")
        command["keepsake_id"] = keepsake_id
        command["mentor_id"] = mentor_id
    return command


def _set_cash_mentor_council_feedback(
    *,
    tone: str,
    title: str,
    message: str,
    rejected_keepsake_id: str | None = None,
) -> None:
    feedback: dict[str, str] = {
        "tone": tone,
        "title": title,
        "message": message,
    }
    if rejected_keepsake_id is not None:
        feedback["rejected_keepsake_id"] = rejected_keepsake_id
    st.session_state["_wfz_cash_mentor_council_feedback"] = feedback


def _cash_mentor_council_public_state(
    player_name: str,
) -> dict[str, object]:
    """Build an answer-free council board from durable server progress."""
    owned, used = _cash_mentor_council_state_sets()
    mentors: list[dict[str, object]] = []
    for mentor in CASH_GAME_MENTORS:
        matched = mentor.keepsake_id in used
        public_mentor: dict[str, object] = {
            "mentor_id": _CASH_MENTOR_COUNCIL_MENTOR_ID_BY_STEP[mentor.step],
            "step": mentor.step,
            "name": mentor.name,
            "role": mentor.role,
            "capability": mentor.capability,
            "image_url": f"/app/static/cash-game-mentor-{mentor.step:02d}.png",
            "matched": matched,
        }
        if matched:
            public_mentor["matched_keepsake"] = {
                "keepsake_id": mentor.keepsake_id,
                "name": mentor.keepsake_name,
                "mark": mentor.keepsake_mark,
            }
            public_mentor["revealed_hint"] = mentor.council_hint
        mentors.append(public_mentor)

    state: dict[str, object] = {
        "player_name": player_name,
        "title": "九席联合复核｜把信物交还给它真正的主人",
        "subtitle": (
            "信物不是通关门票。正确交付会解锁一种研究方法；"
            "没有信物也可以继续接受真实历史调查。"
        ),
        "mentors": mentors,
        "keepsakes": [
            {
                "keepsake_id": mentor.keepsake_id,
                "name": mentor.keepsake_name,
                "mark": mentor.keepsake_mark,
                "status": (
                    "matched" if mentor.keepsake_id in used else "available"
                ),
            }
            for mentor in CASH_GAME_MENTORS
            if mentor.keepsake_id in owned
        ],
        "acknowledged_command_id": st.session_state.get(
            "_wfz_cash_mentor_council_last_command_id", ""
        ),
        "counts": {
            "discovered": len(owned),
            "matched": len(used),
        },
        "can_continue": True,
    }
    feedback = st.session_state.get("_wfz_cash_mentor_council_feedback")
    if isinstance(feedback, Mapping):
        state["feedback"] = dict(feedback)
    return state


def _process_cash_mentor_council_command(raw_command: object) -> None:
    """Apply one strict council match or toolbar action on the server."""
    candidate_command_id = (
        raw_command.get("command_id")
        if isinstance(raw_command, Mapping)
        else None
    )
    if (
        isinstance(candidate_command_id, str)
        and candidate_command_id
        == st.session_state.get("_wfz_cash_mentor_council_last_trigger_id")
    ):
        return

    revision = _cash_mentor_council_revision()
    try:
        command = _normalise_cash_mentor_council_command(
            raw_command,
            revision=revision,
        )
    except ValueError as error:
        can_acknowledge = (
            isinstance(candidate_command_id, str)
            and bool(
                _CASH_MENTOR_COUNCIL_COMMAND_ID_PATTERN.fullmatch(
                    candidate_command_id
                )
            )
        )
        if can_acknowledge:
            st.session_state[
                "_wfz_cash_mentor_council_last_trigger_id"
            ] = candidate_command_id
        _set_cash_mentor_council_feedback(
            tone="error",
            title="联合复核终端拒绝了这条命令",
            message=str(error),
        )
        if can_acknowledge:
            st.rerun()
        return

    command_id = str(command["command_id"])
    action = str(command["action"])
    st.session_state[
        "_wfz_cash_mentor_council_last_trigger_id"
    ] = command_id
    st.session_state[
        "_wfz_cash_mentor_council_last_command_id"
    ] = command_id

    if action in _CASH_MENTOR_COUNCIL_UI_ACTIONS:
        if action == "continue_investigation":
            _advance_game("migration")
            return
        if action == "go_back":
            # The formal hearing is already signed and its final task was
            # intentionally cleared.  Re-entering the generic Stage-7 path
            # would initialise a fresh Stage-8 hearing and destroy the meaning
            # of completion.  Keep the sealed checkpoint and explain the
            # boundary instead of silently forcing a replay.
            _set_cash_mentor_council_feedback(
                tone="info",
                title="第八幕已经封存｜联合复核会保持打开",
                message=(
                    "已通过的三轮答辩不会因返回操作而重置。"
                    "你可以继续核对信物，或直接接受真实历史调查。"
                ),
            )
            st.rerun()
            return
        if action == "rename_player":
            st.session_state["_wfz_cash_game_overlay"] = "rename"
            st.rerun()
            return
        if action == "restart_game":
            st.session_state["_wfz_cash_game_overlay"] = "reset"
            st.rerun()
            return
        st.session_state.pop("_wfz_cash_game_overlay", None)
        _switch_page("home")
        return

    owned, used = _cash_mentor_council_state_sets()
    keepsake_id = str(command["keepsake_id"])
    mentor_id = str(command["mentor_id"])
    selected_mentor = _CASH_MENTOR_COUNCIL_MENTOR_BY_ID[mentor_id]
    expected_mentor = MENTOR_BY_KEEPSAKE[keepsake_id]
    if keepsake_id not in owned:
        _set_cash_mentor_council_feedback(
            tone="warning",
            title="信物栏拒绝了这次交付",
            message="这件信物尚未在当前案卷中发现，不能凭空交付。",
            rejected_keepsake_id=keepsake_id,
        )
        st.rerun()
        return
    if keepsake_id in used:
        _set_cash_mentor_council_feedback(
            tone="info",
            title="这件信物已经完成交付",
            message="已解锁的方法仍保留在对应席位，不会重复计数。",
        )
        st.rerun()
        return
    if selected_mentor is not expected_mentor:
        _set_cash_mentor_council_feedback(
            tone="warning",
            title="信物没有被接收｜物品仍在你的手中",
            message=(
                "别按人物气场猜。把信物的用途与角色负责的研究方法"
                "重新对应；错配不会消耗信物。"
            ),
            rejected_keepsake_id=keepsake_id,
        )
        st.rerun()
        return

    st.session_state["cash_game_used_hints"] = normalise_keepsake_ids(
        [*used, keepsake_id]
    )
    _set_cash_mentor_council_feedback(
        tone="success",
        title=f"交付成功｜{expected_mentor.name}的复核方法已解锁",
        message=expected_mentor.council_hint,
    )
    st.rerun()


def _render_cash_mentor_council(player_name: str) -> None:
    """Render the final nine-seat handoff as one full-screen component."""
    revision = _cash_mentor_council_revision()
    state = _cash_mentor_council_public_state(player_name)
    with st.container(key="cash_mentor_council_scene"):
        try:
            result = render_cash_mentor_council(
                state=state,
                task_id=_CASH_MENTOR_COUNCIL_TASK_ID,
                revision=revision,
                key="wfz_cash_mentor_council_case_01",
                on_command_change=lambda: None,
            )
        except (ValueError, st.errors.StreamlitAPIException) as error:
            if "is not registered" not in str(error):
                raise
            return

    raw_command = getattr(result, "command", None)
    if raw_command is None and isinstance(result, Mapping):
        raw_command = result.get("command")
    if raw_command is not None:
        _process_cash_mentor_council_command(raw_command)


def _render_cash_defense_node_legacy(player_name: str) -> None:
    """Render the three-round formal defence with one shared life pool."""
    _show_cash_visual_stage(
        8,
        "审查席已经亮灯",
        "三轮答辩共用三次容错。结论、边界与下一步核验缺一不可。",
        scene_label="REVIEW COMMITTEE",
    )
    stage = str(st.session_state.get("cash_case_stage", "defense"))
    lives = int(st.session_state.get("cash_defense_lives", 3))
    round_index = int(st.session_state.get("cash_defense_round_index", 0))
    attempt_index = int(
        st.session_state.get("cash_defense_attempt_index", 0)
    )

    st.divider()
    st.caption("正式审查 · REVIEW COMMITTEE")
    st.subheader("三轮结论答辩")

    if stage == "defense_failed":
        st.error("本轮三次容错机会已经用完｜案件退回重新调查。")
        with st.container(border=True):
            st.markdown(f"#### 调查员 {escape(player_name)}，委员会暂不签字")
            st.write(
                "你保留调查员代号和已学内容，但不能沿用上一套文件与"
                "答案。返回办公室后，系统会更换客户、金额、期限和材料"
                "顺序；重新组成证据链，才能再次进入答辩。"
            )
        if st.button(
            "返回办公室｜领取全新调查卷宗",
            type="primary",
            width="stretch",
            key="restart_cash_evidence_after_defense",
        ):
            st.session_state["cash_evidence_attempt_index"] = (
                int(st.session_state.get("cash_evidence_attempt_index", 0))
                + 1
            )
            st.session_state.pop("cash_evidence_explanation", None)
            st.session_state["cash_discovered_document_ids"] = []
            st.session_state.pop("cash_cross_check_explanation", None)
            st.session_state.pop("cash_defense_feedback", None)
            _advance_game("investigation")
        return

    if stage in {"case_completed", "migration_completed"}:
        _render_cash_mentor_council(player_name)
        return

    question = build_cash_defense_question(round_index, attempt_index)
    life_display = "❤️" * lives + "🩶" * (3 - lives)
    with st.container(border=True):
        st.markdown(f"#### {life_display}　剩余 {lives} 次容错机会")
        st.caption(
            f"第 {question['round_number']} / 3 轮｜"
            f"{question['round_title']}｜动态答辩卷第"
            f" {question['attempt_number']} 版"
        )
        st.write(
            "三轮共用三条生命。未选择答案不会扣生命；答错会扣除一次"
            "机会，并立即换成新的公司和证据，不能记忆上一题。"
        )

    feedback = st.session_state.pop("cash_defense_feedback", None)
    if isinstance(feedback, str):
        st.warning(feedback)

    with st.form(
        key=f"cash_defense_form_{question['question_id']}",
        border=True,
    ):
        st.markdown(f"#### 新案卷｜{question['company_name']}")
        evidence_cards = "".join(
            '<div class="wfz-defense-evidence">'
            f'<b>{index:02d}</b><span>{escape(str(evidence_item))}</span>'
            "</div>"
            for index, evidence_item in enumerate(
                question["evidence_items"],
                start=1,
            )
        )
        st.html(
            '<div class="wfz-defense-dossier" '
            f'aria-label="委员会确认材料">{evidence_cards}</div>'
        )
        st.markdown(f"**{question['prompt']}**")
        selected_option = st.radio(
            "选择唯一最严谨的答辩意见",
            options=question["options"],
            index=None,
            key=f"cash_defense_answer_{question['question_id']}",
        )
        submitted = st.form_submit_button(
            "向委员会提交意见",
            type="primary",
            width="stretch",
        )

    if not submitted:
        return
    if selected_option is None:
        st.warning("请先选择一项答辩意见。空白提交不会扣除生命。")
        return
    if selected_option == question["correct_option"]:
        completed_explanations = list(
            st.session_state.get(
                "cash_defense_completed_explanations",
                [],
            )
        )
        completed_explanations.append(question["explanation"])
        st.session_state["cash_defense_completed_explanations"] = (
            completed_explanations
        )
        if round_index == 2:
            # The reward overlay is intentionally transient, but completion is
            # not.  Persist the terminal stage before opening the keepsake
            # reward so a refresh cannot remount and replay the final hearing.
            st.session_state["cash_case_stage"] = "case_completed"
            _queue_cash_game_keepsake_reward(8, "case_completed")
        else:
            st.session_state["cash_defense_round_index"] = round_index + 1
            st.session_state["cash_defense_attempt_index"] = attempt_index + 1
            st.session_state["cash_defense_feedback"] = (
                f"第{round_index + 1}轮通过。{question['explanation']}"
            )
        st.rerun()

    remaining_lives = lives - 1
    st.session_state["cash_defense_lives"] = remaining_lives
    st.session_state["cash_defense_attempt_index"] = attempt_index + 1
    if remaining_lives <= 0:
        st.session_state["cash_case_stage"] = "defense_failed"
    else:
        st.session_state["cash_defense_feedback"] = (
            "这项意见没有同时尊重证据和判断边界，已扣除一次容错机会。"
            "委员会已经换成新公司与新证据，请重新推理。"
        )
    st.rerun()


_CASH_DEFENSE_COMMITTEE_VERSION = 1
_CASH_DEFENSE_COMMITTEE_COMMAND_ID_PATTERN = re.compile(
    r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}\Z"
)
_CASH_DEFENSE_COMMITTEE_COMMON_FIELDS = frozenset(
    {"schema_version", "command_id", "task_id", "revision", "action"}
)
_CASH_DEFENSE_COMMITTEE_UI_ACTIONS = frozenset(
    {"go_back", "rename_player", "restart_game", "exit_game"}
)
_CASH_DEFENSE_COMMITTEE_KEEPSAKE_ACTION = "discover_keepsake"
_CASH_DEFENSE_COMMITTEE_SEATS = (
    "conclusion_strength",
    "evidence_boundary",
    "next_action",
)


def _clear_cash_defense_committee_scene_state() -> None:
    """Clear only the Stage 8 v2 checkpoint and transient acknowledgements."""
    for key in list(st.session_state):
        if str(key).startswith(
            ("cash_defense_committee_", "_wfz_cash_defense_committee_")
        ):
            st.session_state.pop(key, None)


def _normalise_cash_defense_committee_control_command(
    raw_command: object,
    *,
    task_id: str,
    revision: int,
) -> dict[str, object]:
    """Strictly accept only the component's common-envelope toolbar actions."""
    if not isinstance(raw_command, Mapping):
        raise ValueError("审查委员会控制命令必须是对象。")
    if set(raw_command) != set(_CASH_DEFENSE_COMMITTEE_COMMON_FIELDS):
        raise ValueError("审查委员会控制命令字段不完整或包含额外字段。")
    schema_version = raw_command.get("schema_version")
    if (
        not isinstance(schema_version, int)
        or isinstance(schema_version, bool)
        or schema_version != 1
    ):
        raise ValueError("审查委员会控制命令schema_version不受支持。")
    command_id = raw_command.get("command_id")
    if (
        not isinstance(command_id, str)
        or not _CASH_DEFENSE_COMMITTEE_COMMAND_ID_PATTERN.fullmatch(
            command_id
        )
    ):
        raise ValueError("审查委员会控制命令command_id格式无效。")
    if raw_command.get("task_id") != task_id:
        raise ValueError("审查委员会控制命令task_id与当前挑战不一致。")
    raw_revision = raw_command.get("revision")
    if (
        not isinstance(raw_revision, int)
        or isinstance(raw_revision, bool)
        or raw_revision != revision
    ):
        raise ValueError("审查委员会控制命令revision已经过期。")
    action = raw_command.get("action")
    if action not in (
        _CASH_DEFENSE_COMMITTEE_UI_ACTIONS
        | {_CASH_DEFENSE_COMMITTEE_KEEPSAKE_ACTION}
    ):
        raise ValueError("审查委员会控制命令action不受支持。")
    return {
        "schema_version": 1,
        "command_id": command_id,
        "task_id": task_id,
        "revision": revision,
        "action": action,
    }


def _set_cash_defense_committee_feedback(
    *,
    tone: str,
    title: str,
    message: str,
) -> None:
    st.session_state["_wfz_cash_defense_committee_feedback"] = {
        "tone": tone,
        "title": title,
        "message": message,
    }


def _defense_committee_safe_counter(
    key: str,
    *,
    default: int,
    minimum: int,
    maximum: int,
) -> int:
    value = st.session_state.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int):
        value = default
    value = max(minimum, min(int(value), maximum))
    st.session_state[key] = value
    return value


def _initialise_cash_defense_committee_scene() -> tuple[
    int,
    int,
    int,
    dict[str, object],
]:
    """Migrate legacy radio rounds and restore one server-verified challenge."""
    version_matches = (
        st.session_state.get("cash_defense_committee_version")
        == _CASH_DEFENSE_COMMITTEE_VERSION
    )
    if not version_matches:
        # A legacy radio answer must not silently count as a passed round in
        # the new three-seat interaction.  Preserve earlier investigation and
        # evidence work, but begin the committee itself from a clean Round 1.
        _clear_cash_defense_committee_scene_state()
        st.session_state["cash_defense_committee_version"] = (
            _CASH_DEFENSE_COMMITTEE_VERSION
        )
        st.session_state["cash_defense_committee_revision"] = 0
        st.session_state["cash_defense_committee_accepted_placements"] = {}
        st.session_state["cash_defense_lives"] = 3
        st.session_state["cash_defense_round_index"] = 0
        st.session_state["cash_defense_attempt_index"] = 0
        st.session_state["cash_defense_completed_explanations"] = []
        st.session_state.pop("cash_defense_feedback", None)
        if st.session_state.get("cash_case_stage") == "defense_failed":
            st.session_state["cash_case_stage"] = "defense"

    round_index = _defense_committee_safe_counter(
        "cash_defense_round_index",
        default=0,
        minimum=0,
        maximum=2,
    )
    challenge_index = _defense_committee_safe_counter(
        "cash_defense_attempt_index",
        default=0,
        minimum=0,
        maximum=10_000,
    )
    revision = _defense_committee_safe_counter(
        "cash_defense_committee_revision",
        default=0,
        minimum=0,
        maximum=1_000_000,
    )
    _defense_committee_safe_counter(
        "cash_defense_lives",
        default=3,
        minimum=0,
        maximum=3,
    )
    task = build_cash_defense_committee_public_task(
        round_index, challenge_index
    )
    task_id = str(task["task_id"])
    if st.session_state.get("cash_defense_committee_task_id") != task_id:
        st.session_state["cash_defense_committee_task_id"] = task_id
        st.session_state["cash_defense_committee_accepted_placements"] = {}
        st.session_state.pop(
            "_wfz_cash_defense_committee_evaluation", None
        )

    # Browser checkpoints are user-controlled.  Re-evaluate every restored
    # mapping against the current server task before calling it "accepted".
    raw_accepted = st.session_state.get(
        "cash_defense_committee_accepted_placements", {}
    )
    accepted_placements: dict[str, str] = {}
    if isinstance(raw_accepted, Mapping) and raw_accepted:
        probe = {
            "schema_version": 1,
            "command_id": "restore-defense-committee",
            "task_id": task_id,
            "revision": revision,
            "action": "submit_committee_statement",
            "placements": dict(raw_accepted),
        }
        try:
            restored_evaluation = evaluate_cash_defense_committee(
                round_index,
                challenge_index,
                probe,
                revision,
            )
            restored_payload = restored_evaluation.get("clean_payload", {})
            restored_mapping = (
                restored_payload.get("placements", {})
                if isinstance(restored_payload, Mapping)
                else {}
            )
            accepted_seats = set(restored_evaluation.get("accepted", []))
            if isinstance(restored_mapping, Mapping):
                accepted_placements = {
                    seat_id: card_id
                    for seat_id, card_id in restored_mapping.items()
                    if seat_id in accepted_seats
                    and isinstance(seat_id, str)
                    and isinstance(card_id, str)
                }
        except ValueError:
            accepted_placements = {}
    st.session_state["cash_defense_committee_accepted_placements"] = (
        accepted_placements
    )
    st.session_state.setdefault("cash_defense_completed_explanations", [])
    return round_index, challenge_index, revision, task


def _cash_defense_committee_public_state(
    task: Mapping[str, object],
    *,
    player_name: str,
) -> dict[str, object]:
    round_index = int(st.session_state.get("cash_defense_round_index", 0))
    mentor = mentor_for_step(8)
    known_keepsakes = set(_cash_game_owned_keepsakes()) | set(
        normalise_keepsake_ids(
            st.session_state.get("cash_game_pending_keepsakes")
        )
    )
    state: dict[str, object] = {
        "task": dict(task),
        "player_name": player_name,
        "lives": int(st.session_state.get("cash_defense_lives", 3)),
        "max_lives": 3,
        "passed_round_numbers": list(range(1, round_index + 1)),
        "progress": {
            "accepted_placements": dict(
                st.session_state.get(
                    "cash_defense_committee_accepted_placements", {}
                )
            )
        },
        "acknowledged_command_id": st.session_state.get(
            "_wfz_cash_defense_committee_last_command_id", ""
        ),
        "keepsake_discovered": mentor.keepsake_id in known_keepsakes,
    }
    evaluation = st.session_state.get(
        "_wfz_cash_defense_committee_evaluation"
    )
    if isinstance(evaluation, Mapping):
        state["evaluation"] = dict(evaluation)
        state["evaluation_task_id"] = evaluation.get("task_id", "")
    feedback = st.session_state.get(
        "_wfz_cash_defense_committee_feedback"
    )
    if isinstance(feedback, Mapping):
        state["feedback"] = dict(feedback)
    return state


def _process_cash_defense_committee_command(
    task: Mapping[str, object],
    raw_command: object,
) -> None:
    """Apply one strict Stage 8 command without reopening earlier scenes."""
    candidate_command_id = (
        raw_command.get("command_id")
        if isinstance(raw_command, Mapping)
        else None
    )
    if (
        isinstance(candidate_command_id, str)
        and candidate_command_id
        == st.session_state.get(
            "_wfz_cash_defense_committee_last_trigger_id"
        )
    ):
        return

    round_index = int(st.session_state.get("cash_defense_round_index", 0))
    challenge_index = int(
        st.session_state.get("cash_defense_attempt_index", 0)
    )
    revision = int(
        st.session_state.get("cash_defense_committee_revision", 0)
    )
    task_id = str(task["task_id"])
    raw_action = (
        raw_command.get("action")
        if isinstance(raw_command, Mapping)
        else None
    )
    try:
        if raw_action in (
            _CASH_DEFENSE_COMMITTEE_UI_ACTIONS
            | {_CASH_DEFENSE_COMMITTEE_KEEPSAKE_ACTION}
        ):
            command = _normalise_cash_defense_committee_control_command(
                raw_command,
                task_id=task_id,
                revision=revision,
            )
        else:
            command = normalise_cash_defense_committee_command(
                round_index,
                challenge_index,
                raw_command,
                revision,
            )
    except ValueError as error:
        can_acknowledge = (
            isinstance(candidate_command_id, str)
            and bool(
                _CASH_DEFENSE_COMMITTEE_COMMAND_ID_PATTERN.fullmatch(
                    candidate_command_id
                )
            )
            and candidate_command_id
            != st.session_state.get(
                "_wfz_cash_defense_committee_last_trigger_id"
            )
        )
        if can_acknowledge:
            st.session_state[
                "_wfz_cash_defense_committee_last_trigger_id"
            ] = candidate_command_id
            st.session_state[
                "_wfz_cash_defense_committee_last_command_id"
            ] = candidate_command_id
            st.session_state.pop(
                "_wfz_cash_defense_committee_evaluation", None
            )
        _set_cash_defense_committee_feedback(
            tone="error",
            title="审查终端拒绝了这条命令",
            message=str(error),
        )
        if can_acknowledge:
            st.rerun()
        return

    command_id = str(command["command_id"])
    action = str(command["action"])
    st.session_state[
        "_wfz_cash_defense_committee_last_trigger_id"
    ] = command_id
    st.session_state[
        "_wfz_cash_defense_committee_last_command_id"
    ] = command_id

    if action in _CASH_DEFENSE_COMMITTEE_UI_ACTIONS:
        st.session_state.pop(
            "_wfz_cash_defense_committee_evaluation", None
        )
        if action == "go_back":
            _go_back_one_cash_game_step("defense")
            return
        if action == "rename_player":
            st.session_state["_wfz_cash_game_overlay"] = "rename"
            st.rerun()
            return
        if action == "restart_game":
            st.session_state["_wfz_cash_game_overlay"] = "reset"
            st.rerun()
            return
        st.session_state.pop("_wfz_cash_game_overlay", None)
        _switch_page("home")
        return

    if action == _CASH_DEFENSE_COMMITTEE_KEEPSAKE_ACTION:
        st.session_state.pop(
            "_wfz_cash_defense_committee_evaluation", None
        )
        mentor = mentor_for_step(8)
        pending = normalise_keepsake_ids(
            st.session_state.get("cash_game_pending_keepsakes")
        )
        if (
            mentor.keepsake_id not in _cash_game_owned_keepsakes()
            and mentor.keepsake_id not in pending
        ):
            st.session_state["cash_game_pending_keepsakes"] = [
                *pending,
                mentor.keepsake_id,
            ]
        _set_cash_defense_committee_feedback(
            tone="success",
            title=f"物品栏新增｜{mentor.keepsake_name}",
            message=(
                "你没有只盯着三张审查席，而是检查了结论背后的反向路径。"
            ),
        )
        st.rerun()
        return

    evaluation = evaluate_cash_defense_committee(
        round_index,
        challenge_index,
        raw_command,
        revision,
    )
    clean_payload = evaluation.get("clean_payload", {})
    placements = (
        clean_payload.get("placements", {})
        if isinstance(clean_payload, Mapping)
        else {}
    )
    accepted_seats = set(evaluation.get("accepted", []))
    existing = dict(
        st.session_state.get(
            "cash_defense_committee_accepted_placements", {}
        )
    )
    if isinstance(placements, Mapping):
        existing.update(
            {
                seat_id: card_id
                for seat_id, card_id in placements.items()
                if seat_id in accepted_seats
                and isinstance(seat_id, str)
                and isinstance(card_id, str)
            }
        )
    st.session_state["cash_defense_committee_accepted_placements"] = existing
    st.session_state["_wfz_cash_defense_committee_evaluation"] = {
        **evaluation,
        "task_id": task_id,
        "command_id": command_id,
    }
    st.session_state["cash_defense_committee_revision"] = min(
        revision + 1, 1_000_000
    )

    if bool(evaluation["complete"]):
        explanations = [
            str(value)
            for value in st.session_state.get(
                "cash_defense_completed_explanations", []
            )
            if isinstance(value, str)
        ][:2]
        explanations.append(str(evaluation["feedback"]))
        st.session_state["cash_defense_completed_explanations"] = explanations
        st.session_state["cash_defense_committee_accepted_placements"] = {}
        st.session_state.pop("cash_defense_committee_task_id", None)
        st.session_state.pop(
            "_wfz_cash_defense_committee_evaluation", None
        )
        if round_index == 2:
            # Keep the terminal checkpoint even if the transient keepsake
            # overlay disappears during a refresh or process restart.
            st.session_state["cash_case_stage"] = "case_completed"
            _queue_cash_game_keepsake_reward(8, "case_completed")
            return
        st.session_state["cash_defense_round_index"] = round_index + 1
        # ``scenario_counter = round + challenge`` in the rules builder.
        # Advancing both counters by one moves two scenario slots, preventing
        # a just-passed challenge from reappearing unchanged in the next
        # formal round (for example Round 1/challenge 2 -> Round 2/challenge 1
        # would otherwise both be the same late-acceptance dossier).
        st.session_state["cash_defense_attempt_index"] = (
            challenge_index + 1
        ) % 4
        _set_cash_defense_committee_feedback(
            tone="success",
            title=f"第 {round_index + 1} 轮通过｜下一席组已亮灯",
            message=str(evaluation["feedback"]),
        )
        st.rerun()
        return

    if bool(evaluation["replace_challenge"]):
        remaining_lives = max(
            int(st.session_state.get("cash_defense_lives", 3)) - 1,
            0,
        )
        exhausted = remaining_lives == 0
        # Three formal errors restart only the current Stage 8 hearing.  The
        # earlier investigation, evidence chain and passed committee rounds
        # remain intact, matching the server rule's explicit boundary.
        st.session_state["cash_defense_lives"] = 3 if exhausted else remaining_lives
        st.session_state["cash_defense_attempt_index"] = min(
            challenge_index + 1, 10_000
        )
        st.session_state["cash_defense_committee_accepted_placements"] = {}
        st.session_state.pop("cash_defense_committee_task_id", None)
        st.session_state.pop(
            "_wfz_cash_defense_committee_evaluation", None
        )
        _set_cash_defense_committee_feedback(
            tone="warning",
            title=(
                "本轮容错已用完｜只重开当前听证"
                if exhausted
                else "正式意见被否决｜已更换当前挑战"
            ),
            message=(
                str(evaluation["feedback"])
                + (
                    " 三次容错已经结算；委员会补发三次新容错，"
                    "已通过轮次与前七幕证据全部保留。"
                    if exhausted
                    else ""
                )
            ),
        )
        st.rerun()
        return

    _set_cash_defense_committee_feedback(
        tone="info",
        title="正确席位已锁定｜空席不扣生命",
        message=str(evaluation["feedback"]),
    )
    st.rerun()


def _render_cash_defense_node(player_name: str) -> None:
    """Render Stage 8 as one full-screen, server-verified committee."""
    stage = str(st.session_state.get("cash_case_stage", "defense"))
    if stage in {"case_completed", "migration_completed"}:
        _render_cash_mentor_council(player_name)
        return
    round_index, challenge_index, revision, task = (
        _initialise_cash_defense_committee_scene()
    )
    if st.session_state.get("cash_case_stage") != "defense":
        st.session_state["cash_case_stage"] = "defense"
    state = _cash_defense_committee_public_state(
        task,
        player_name=player_name,
    )
    with st.container(key="cash_defense_committee_scene"):
        try:
            result = render_cash_defense_committee(
                state=state,
                task_id=str(task["task_id"]),
                revision=revision,
                draft_storage_key="wfz.cash-defense-committee.v1",
                key="wfz_cash_defense_committee_stage_8",
                on_command_change=lambda: None,
            )
        except (ValueError, st.errors.StreamlitAPIException) as error:
            if "is not registered" not in str(error):
                raise
            return

    raw_command = getattr(result, "command", None)
    if raw_command is None and isinstance(result, Mapping):
        raw_command = result.get("command")
    if raw_command is not None:
        _process_cash_defense_committee_command(task, raw_command)


def _render_cash_game_controls(stage: str) -> None:
    """Render always-available, reversible controls inside the game HUD."""
    with st.container(key="cash_game_controls"):
        control_columns = st.columns(3)
        with control_columns[0]:
            if st.button(
                "← 上一步",
                key="cash_game_go_back",
                width="stretch",
            ):
                _go_back_one_cash_game_step(stage)
        with control_columns[1]:
            if st.button(
                "修改代号",
                key="cash_game_open_rename",
                width="stretch",
            ):
                st.session_state["_wfz_cash_game_overlay"] = "rename"
                st.rerun()
        with control_columns[2]:
            if st.button(
                "重新开始",
                key="cash_game_open_reset",
                width="stretch",
            ):
                st.session_state["_wfz_cash_game_overlay"] = "reset"
                st.rerun()


def _queue_cash_game_keepsake_reward(
    step: int,
    next_stage: str,
    *,
    require_discovery: bool = True,
) -> None:
    """Award one scene keepsake before continuing to the next scene."""
    mentor = mentor_for_step(step)
    owned = _cash_game_owned_keepsakes()
    if mentor.keepsake_id in owned:
        _advance_game(next_stage)
    pending = normalise_keepsake_ids(
        st.session_state.get("cash_game_pending_keepsakes")
    )
    if require_discovery and mentor.keepsake_id not in pending:
        _advance_game(next_stage)
    st.session_state["cash_game_keepsakes"] = [
        *owned,
        mentor.keepsake_id,
    ]
    st.session_state["cash_game_pending_keepsakes"] = [
        keepsake_id
        for keepsake_id in pending
        if keepsake_id != mentor.keepsake_id
    ]
    st.session_state["_wfz_cash_game_reward_step"] = mentor.step
    st.session_state["_wfz_cash_game_reward_next_stage"] = next_stage
    st.session_state["_wfz_cash_game_overlay"] = "reward"
    st.rerun()


def _render_cash_hidden_keepsake_hotspot(step: int) -> None:
    """Place one unobtrusive escape-room object in scenes two through eight."""
    if not 2 <= step <= 8:
        return
    mentor = mentor_for_step(step)
    owned = set(_cash_game_owned_keepsakes())
    pending = set(
        normalise_keepsake_ids(
            st.session_state.get("cash_game_pending_keepsakes")
        )
    )
    if mentor.keepsake_id in owned or mentor.keepsake_id in pending:
        return
    with st.container(key=f"cash_hidden_keepsake_{step}"):
        if st.button(
            "·",
            key=f"discover_cash_keepsake_{mentor.keepsake_id}",
            help="这里的反光不像普通界面装饰。",
        ):
            st.session_state["cash_game_pending_keepsakes"] = (
                normalise_keepsake_ids([*pending, mentor.keepsake_id])
            )
            st.toast(
                "你触到了一件不属于场景陈设的东西。先完成本幕。",
                icon="🔎",
            )
            st.rerun()


def _render_cash_game_reward_overlay(player_name: str) -> None:
    """Reveal a newly collected keepsake without turning it into a certificate."""
    reward_step = int(st.session_state.get("_wfz_cash_game_reward_step", 1))
    mentor = mentor_for_step(reward_step)
    next_stage = str(
        st.session_state.get("_wfz_cash_game_reward_next_stage", "briefing")
    )
    mentor_image = f"/app/static/cash-game-mentor-{mentor.step:02d}.png"
    st.html(
        f"""
        <section class="wfz-keepsake-reward" aria-label="获得角色信物">
            <div class="wfz-keepsake-reward-portrait"
                 style="background-image:url('{mentor_image}');background-size:cover;
                        background-position:center;"></div>
            <div class="wfz-keepsake-reward-copy">
                <small>HIDDEN OBJECT RECOVERED · SCENE {mentor.step:02d}</small>
                <h2>{escape(player_name)}，你获得了“{escape(mentor.keepsake_name)}”</h2>
                <p>{escape(mentor.name)}把它留给真正看见细节的人。它将在最终会师时，
                   换取一条属于“{escape(mentor.role)}”的思考提醒。</p>
                <div class="wfz-keepsake-reward-mark">{escape(mentor.keepsake_mark)}</div>
                <blockquote>{escape(mentor.reminder)}</blockquote>
                <span>别把“页面允许继续”，误认为“这一幕已经没有东西值得再看”。</span>
            </div>
        </section>
        """
    )
    if st.button(
        "收起信物｜继续案件",
        type="primary",
        width="stretch",
        key=f"accept_cash_keepsake_{mentor.keepsake_id}",
    ):
        st.session_state.pop("_wfz_cash_game_reward_step", None)
        st.session_state.pop("_wfz_cash_game_reward_next_stage", None)
        st.session_state.pop("_wfz_cash_game_overlay", None)
        _advance_game(next_stage)


def _render_cash_game_control_overlay(player_name: str) -> None:
    """Render rename/reset confirmation without leaving the game route."""
    overlay = str(st.session_state.get("_wfz_cash_game_overlay", ""))
    with st.container(key="cash_game_control_overlay"):
        if overlay == "rename":
            st.html(
                """
                <section class="wfz-game-control-scene">
                    <small>IDENTITY CONTROL · SAFE EDIT</small>
                    <h2>修改调查员代号</h2>
                    <p>只修改称呼，不会清除当前关卡、生命或已经找到的证据。</p>
                </section>
                """
            )
            with st.form("cash_game_rename_form", border=True):
                renamed_value = st.text_input(
                    "新的调查员代号",
                    value=player_name,
                    max_chars=12,
                    help="中文或英文，最多12个字符；不要填写真实姓名或电话。",
                )
                rename_submitted = st.form_submit_button(
                    "确认修改｜保留当前进度",
                    type="primary",
                    width="stretch",
                )
            if rename_submitted:
                normalised_name = _normalise_game_player_name(renamed_value)
                if not normalised_name:
                    st.error("请填写一个有效的调查员代号。")
                else:
                    st.session_state["game_player_name"] = normalised_name
                    st.session_state.pop("cash_identity_required", None)
                    _queue_honour_alias_update(normalised_name)
                    st.session_state.pop("_wfz_cash_game_overlay", None)
                    st.rerun()
        elif overlay == "reset":
            st.html(
                """
                <section class="wfz-game-control-scene wfz-game-control-scene--reset">
                    <small>CASE CONTROL · CONFIRM RESTART</small>
                    <h2>选择重新开始的位置</h2>
                    <p>两种选择都会清除本轮关卡、答案和生命记录；研究案件数据不受影响。</p>
                </section>
                """
            )
            reset_columns = st.columns(2)
            with reset_columns[0]:
                if st.button(
                    "保留代号｜从教学重新开始",
                    type="primary",
                    key="cash_game_reset_keep_identity",
                    width="stretch",
                ):
                    _restart_cash_game(require_new_identity=False)
                st.caption("保留当前称呼，回到取名后的零基础教学。")
            with reset_columns[1]:
                if st.button(
                    "清除代号｜返回取名页",
                    key="cash_game_reset_to_identity",
                    width="stretch",
                ):
                    _restart_cash_game(require_new_identity=True)
                st.caption("清除本轮进度，在游戏序章重新输入代号。")
            st.info(
                "第03幕教学练习答错不扣生命；第08幕正式答辩三次失败后，"
                "只重开当前听证，前七幕调查成果和已通过轮次仍会保留。"
            )
        if st.button(
            "取消｜返回当前案件",
            key="cash_game_close_control_overlay",
            width="stretch",
        ):
            st.session_state.pop("_wfz_cash_game_overlay", None)
            st.rerun()


def _render_cash_teaching_node() -> None:
    """Render role creation and the zero-assumption teaching scene."""
    player_name = str(st.session_state.get("game_player_name", "")).strip()
    if st.session_state.get("cash_identity_required") is True:
        player_name = ""
    if not player_name:
        st.html(
            """
            <section class="wfz-intake-scene" aria-label="消失的现金案件接入现场">
                <div class="wfz-intake-vignette"></div>
                <div class="wfz-intake-mission">
                    <span>CASE 01 · ACCESS REQUEST</span>
                    <strong>《消失的现金》</strong>
                    <p>利润上涨 38%，经营现金流下降 22%。先别急着定罪。</p>
                </div>
                <div class="wfz-intake-objectives" aria-label="案件规则">
                    <span>九幕连续调查</span>
                    <span>退出仍可续查</span>
                    <span>正式判断三次容错</span>
                </div>
                <div class="wfz-intake-dialogue">
                    <small>周既白 · 证据边界官 · 加密通讯</small>
                    <strong>门已经打开，但案卷还不认识你。</strong>
                    <p>先给故事里的自己取一个名字。别用真实姓名——代号不是账户，也不会与别人合并。</p>
                </div>
            </section>
            """
        )
        first_mentor = mentor_for_step(1)
        if first_mentor.keepsake_id not in _cash_game_owned_keepsakes():
            with st.container(key="cash_hidden_keepsake_one"):
                if st.button(
                    "·",
                    key="discover_blank_access_card",
                    help="案卷封套边缘似乎反了一下光。",
                ):
                    _queue_cash_game_keepsake_reward(
                        1,
                        "briefing",
                        require_discovery=False,
                    )
        with st.form("game_player_identity_form", border=True):
            st.markdown("#### 给故事里的自己取一个名字")
            st.caption(
                "调查主任会用它称呼你。请勿填写姓名、电话等真实信息。"
            )
            entered_name = st.text_input(
                "在案件终端输入调查员代号",
                placeholder="中文或英文，最多12个字符",
                max_chars=12,
                key="game_player_identity_input",
            )
            identity_submitted = st.form_submit_button(
                "确认代号｜进入零基础教学",
                type="primary",
                width="stretch",
            )
        if identity_submitted:
            normalised_name = _normalise_game_player_name(entered_name)
            if not normalised_name:
                st.error("请先填写一个调查员代号。")
                return
            st.session_state["game_player_name"] = normalised_name
            st.session_state.pop("cash_identity_required", None)
            _queue_honour_alias_update(normalised_name)
            st.session_state["cash_case_stage"] = "briefing"
            st.session_state["cash_case_attempt_index"] = 0
            st.rerun()
        return

    _show_cash_visual_stage(
        2,
        "两只时钟，两种真相",
        "利润记录业务完成，现金记录真实收付。先理解，再碰下一份案卷。",
        scene_label="ZERO-BASE BRIEFING",
    )

    st.html(
        f"""
        <section class="wfz-concept-board" aria-label="利润与现金教学台">
            <article class="wfz-concept-card">
                <b>01</b><strong>利润时钟</strong>
                <span>问业务是否已经完成，以及收入减去相关成本后留下多少。</span>
            </article>
            <article class="wfz-concept-card">
                <b>02</b><strong>现金时钟</strong>
                <span>只认账户里真正收到和付出的金额；应收款不等于现金。</span>
            </article>
            <article class="wfz-concept-card">
                <b>03</b><strong>调查边界</strong>
                <span>两只时钟不同步只是线索。合同、验收与回款才能解释原因。</span>
            </article>
        </section>
        <div class="wfz-council-hint">
            <strong>给 {escape(player_name)} 的第一条调查准则</strong>
            <p>利润看“业务完成了吗”；现金看“钱真的动了吗”。</p>
        </div>
        """
    )
    if st.button(
        "我已分清两只时钟｜调取业务档案",
        type="primary",
        width="stretch",
        key="cash_case_start_practice",
    ):
        _queue_cash_game_keepsake_reward(2, "practice")


_CASH_DUAL_CLOCK_SCENE_VERSION = 1
_CASH_DUAL_CLOCK_PHASES = ("routes", "hypothesis", "orders", "door")
_CASH_DUAL_CLOCK_PUBLIC_COMMAND_FIELDS = frozenset(
    {
        "schema_version",
        "command_id",
        "question_id",
        "revision",
        "action",
    }
)
_CASH_DUAL_CLOCK_UI_ACTIONS = frozenset(
    {"go_back", "rename_player", "restart_game", "exit_game"}
)
_CASH_DUAL_CLOCK_COMMAND_ID_PATTERN = re.compile(
    r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}\Z"
)


def _normalise_cash_dual_clock_ui_command(
    question: Mapping[str, object],
    raw_command: Mapping[object, object],
    revision: int,
) -> str:
    """Validate one control action against the public command envelope."""
    if set(raw_command) != _CASH_DUAL_CLOCK_PUBLIC_COMMAND_FIELDS:
        raise ValueError(
            "界面控制命令字段不完整，或包含未公开字段。请刷新本幕后重试。"
        )
    schema_version = raw_command.get("schema_version")
    if (
        isinstance(schema_version, bool)
        or not isinstance(schema_version, int)
        or schema_version != 1
    ):
        raise ValueError("界面控制命令版本无效。请刷新本幕后重试。")
    command_id = raw_command.get("command_id")
    if not isinstance(command_id, str) or not (
        _CASH_DUAL_CLOCK_COMMAND_ID_PATTERN.fullmatch(command_id)
    ):
        raise ValueError("界面控制命令编号无效。请刷新本幕后重试。")
    question_id = raw_command.get("question_id")
    if not isinstance(question_id, str) or question_id != question.get(
        "question_id"
    ):
        raise ValueError("这条界面控制命令不属于当前卷宗。")
    command_revision = raw_command.get("revision")
    if (
        isinstance(command_revision, bool)
        or not isinstance(command_revision, int)
        or command_revision != revision
    ):
        raise ValueError("这条界面控制命令已经过期。请按当前画面重新操作。")
    action = raw_command.get("action")
    if not isinstance(action, str) or action not in _CASH_DUAL_CLOCK_UI_ACTIONS:
        raise ValueError("当前画面不接受这项界面控制操作。")
    return action


def _initialise_cash_dual_clock_scene() -> None:
    """Migrate only scene three away from the former form-based prototype."""
    if (
        st.session_state.get("cash_dual_clock_version")
        == _CASH_DUAL_CLOCK_SCENE_VERSION
    ):
        phase = st.session_state.get("cash_dual_clock_phase")
        if phase not in _CASH_DUAL_CLOCK_PHASES:
            st.session_state["cash_dual_clock_phase"] = "routes"
        return

    obsolete_keys = {
        "cash_clock_assignment_unlocked",
        "cash_gap_hypothesis_unlocked",
        "cash_investigation_orders_unlocked",
        "cash_timing_order_ids",
        "cash_timing_order_question_id",
        "cash_timing_order_completed_question_id",
        "cash_case_feedback",
    }
    for key in list(st.session_state):
        if key in obsolete_keys or str(key).startswith(
            (
                "cash_profit_clock_",
                "cash_cash_clock_",
                "cash_case_inference_",
                "_wfz_cash_dual_clock_",
            )
        ):
            st.session_state.pop(key, None)
    if st.session_state.get("cash_case_stage") in {
        "timing_completed",
        "completed",
    }:
        st.session_state["cash_case_stage"] = "practice"
    st.session_state["cash_dual_clock_version"] = (
        _CASH_DUAL_CLOCK_SCENE_VERSION
    )
    st.session_state["cash_dual_clock_revision"] = 0
    st.session_state["cash_dual_clock_phase"] = "routes"


def _cash_dual_clock_feedback() -> dict[str, object]:
    """Return a bounded public feedback card for the visual component."""
    raw = st.session_state.get("_wfz_cash_dual_clock_feedback")
    if isinstance(raw, Mapping):
        return {
            "tone": str(raw.get("tone", "neutral"))[:20],
            "label": str(raw.get("label", "调查室回执"))[:40],
            "title": str(raw.get("title", "操作已记录"))[:100],
            "message": str(raw.get("message", ""))[:320],
        }
    return {
        "tone": "neutral",
        "label": "程砚舟 · 双钟归因分析师",
        "title": "别急着算。先决定每条事实能敲响哪只钟。",
        "message": (
            "拖拽只是动作，归因才是判断。电脑可拖动；手机可先点材料，"
            "再点目标区域。"
        ),
    }


def _cash_dual_clock_public_state(
    question: Mapping[str, object],
    player_name: str,
) -> dict[str, object]:
    """Build the answer-free scene data rendered by the browser component."""
    phase = str(st.session_state.get("cash_dual_clock_phase", "routes"))
    draft_key = f"_wfz_cash_dual_clock_placements_{phase}"
    raw_placements = st.session_state.get(draft_key, {})
    placements = dict(raw_placements) if isinstance(raw_placements, Mapping) else {}
    outstanding_wan = int(question["revenue_wan"]) - int(
        question["cash_collected_wan"]
    )
    mentor = mentor_for_step(3)
    discovered = mentor.keepsake_id in set(
        [
            *_cash_game_owned_keepsakes(),
            *normalise_keepsake_ids(
                st.session_state.get("cash_game_pending_keepsakes")
            ),
        ]
    )
    event_cards = question["event_cards"]
    assert isinstance(event_cards, list)
    return {
        "phase": phase,
        "case_title": "CASE 01｜消失的现金 · 双时钟实验室",
        "status_label": f"{player_name}｜第 {_CASH_DUAL_CLOCK_PHASES.index(phase) + 1} / 4 段",
        "save_label": "本机草稿自动保存",
        "npc": {
            "name": mentor.name,
            "role": mentor.role,
            "line": mentor.reminder,
            "image_url": "/app/static/cash-game-mentor-03.png",
        },
        "cards": [
            {
                "id": event["event_id"],
                "eyebrow": event["date_label"],
                "title": event["title"],
                "body": event["detail"],
            }
            for event in event_cards
        ],
        "zones": [
            {
                "id": "profit",
                "title": "利润时钟",
                "hint": "履约确认与相关成本发生",
            },
            {
                "id": "cash",
                "title": "现金时钟",
                "hint": "银行账户真实收到或付出",
            },
            {
                "id": "both",
                "title": "两只钟同时触发",
                "hint": "同一事实同时改变利润与现金",
            },
            {
                "id": "neither",
                "title": "本月暂不触发",
                "hint": "材料存在，但尚未改变本月两表",
            },
        ],
        "metrics": {
            "profit": f"{int(question['profit_effect_wan']):+d} 万元",
            "cash": f"{int(question['cash_effect_wan']):+d} 万元",
            "gap": f"{outstanding_wan} 万元",
        },
        "gap_token": {
            "id": "profit-cash-gap",
            "title": f"{outstanding_wan} 万元",
            "body": "利润与现金的差额｜尚待解释",
        },
        "hypothesis_slots": [
            {
                "id": "receivable_pending",
                "title": "可能形成应收款｜待核实",
                "hint": "提出能被后续证据支持或推翻的假设",
            },
            {
                "id": "proven_fraud",
                "title": "已经证明造假",
                "hint": "把风险信号直接升级为最终结论",
            },
            {
                "id": "customer_default",
                "title": "客户已经违约",
                "hint": "尚未检查到期日与账龄",
            },
            {
                "id": "cash_received",
                "title": "本月已经收到现金",
                "hint": "用确认收入或付款承诺代替银行到账",
            },
        ],
        "materials": [
            {
                "id": "contract_acceptance",
                "title": "合同条款＋客户验收",
                "body": "确认服务内容、履约时点和客户签收。",
            },
            {
                "id": "receivable_aging",
                "title": "期末应收明细＋账龄",
                "body": "核对年末余额、到期日和客户构成。",
            },
            {
                "id": "bank_statement",
                "title": "期后银行流水",
                "body": "追查报告期后是否真实收到款项。",
            },
            {
                "id": "management_promise",
                "title": "管理层口头承诺",
                "body": "客户肯定会付——这句话能否代替证据？",
            },
        ],
        "evidence_pockets": [
            {
                "id": "income_boundary",
                "title": "调查令 01｜收入边界",
                "hint": "收入是否真的赚到？",
            },
            {
                "id": "receivable_existence",
                "title": "调查令 02｜应收存在",
                "hint": "年末未收款是否真实存在？",
            },
            {
                "id": "subsequent_cash",
                "title": "调查令 03｜期后回款",
                "hint": "后来是否真正到账？",
            },
            {
                "id": "discarded",
                "title": "方向线索｜不能替代证据",
                "hint": "保留提示，但不放入证据口袋。",
            },
        ],
        "issued_order": {
            "id": "issued-investigation-order",
            "title": "《消失的现金》调查令",
            "body": (
                "利润与现金差额已解释为待核实假设；三条证据路径已经签发。"
            ),
        },
        "door": {
            "id": "evidence-room-door",
            "title": "办公室证据室门禁",
            "hint": "拖入已签发调查令｜进入空间取证",
        },
        "placements": placements,
        "acknowledged_command_id": str(
            st.session_state.get(
                "_wfz_cash_dual_clock_last_command_id", ""
            )
        ),
        "draft_status": str(
            st.session_state.get("_wfz_cash_dual_clock_draft_status", "")
        ),
        "feedback": _cash_dual_clock_feedback(),
        "keepsake_discovered": discovered,
    }


def _set_cash_dual_clock_feedback(
    *, tone: str, title: str, message: str
) -> None:
    st.session_state["_wfz_cash_dual_clock_feedback"] = {
        "tone": tone,
        "label": "程砚舟 · Python 核验回执",
        "title": title,
        "message": message,
    }


def _process_cash_dual_clock_command(
    question: Mapping[str, object], raw_command: object
) -> None:
    """Validate one visual command and advance only an earned checkpoint."""
    if not isinstance(raw_command, Mapping):
        return
    candidate_command_id = raw_command.get("command_id")
    if not isinstance(candidate_command_id, str) or not candidate_command_id:
        return
    revision = int(st.session_state.get("cash_dual_clock_revision", 0))
    raw_action = raw_command.get("action")
    if (
        isinstance(raw_action, str)
        and raw_action in _CASH_DUAL_CLOCK_UI_ACTIONS
    ):
        if (
            st.session_state.get(
                "_wfz_cash_dual_clock_last_ui_command_id"
            )
            == candidate_command_id
        ):
            return
        try:
            ui_action = _normalise_cash_dual_clock_ui_command(
                question, raw_command, revision
            )
        except ValueError as error:
            if _CASH_DUAL_CLOCK_COMMAND_ID_PATTERN.fullmatch(
                candidate_command_id
            ):
                st.session_state[
                    "_wfz_cash_dual_clock_last_ui_command_id"
                ] = candidate_command_id
            _set_cash_dual_clock_feedback(
                tone="error",
                title="这次界面操作没有进入案卷",
                message=str(error),
            )
            st.session_state["_wfz_cash_dual_clock_draft_status"] = (
                "rejected"
            )
            st.rerun()
            return

        st.session_state["_wfz_cash_dual_clock_last_ui_command_id"] = (
            candidate_command_id
        )
        # Navigation controls must not silently clear the component's local
        # draft. Rename and restart deliberately open the existing overlays;
        # the user still confirms any destructive choice there.
        st.session_state["_wfz_cash_dual_clock_draft_status"] = "preserve"
        if ui_action == "go_back":
            _go_back_one_cash_game_step("practice")
            return
        if ui_action == "rename_player":
            st.session_state["_wfz_cash_game_overlay"] = "rename"
            st.rerun()
            return
        if ui_action == "restart_game":
            st.session_state["_wfz_cash_game_overlay"] = "reset"
            st.rerun()
            return
        st.session_state.pop("_wfz_cash_game_overlay", None)
        _switch_page("home")
        return

    candidate_command_id = candidate_command_id[:128]
    if (
        st.session_state.get("_wfz_cash_dual_clock_last_command_id")
        == candidate_command_id
        or st.session_state.get(
            "_wfz_cash_dual_clock_last_rejected_command_id"
        )
        == candidate_command_id
    ):
        return
    try:
        command = normalise_cash_clock_command(
            question, raw_command, revision  # type: ignore[arg-type]
        )
    except ValueError as error:
        # Rejected protocol messages must be deduplicated without being
        # advertised to the browser as a server acknowledgement. Otherwise a
        # malformed command could overwrite the player's unsubmitted draft.
        st.session_state[
            "_wfz_cash_dual_clock_last_rejected_command_id"
        ] = candidate_command_id
        _set_cash_dual_clock_feedback(
            tone="error",
            title="这次操作没有进入案卷",
            message=str(error),
        )
        st.session_state["_wfz_cash_dual_clock_draft_status"] = "rejected"
        st.rerun()
        return

    st.session_state.pop(
        "_wfz_cash_dual_clock_last_rejected_command_id", None
    )
    st.session_state["_wfz_cash_dual_clock_last_command_id"] = (
        candidate_command_id
    )

    phase = str(st.session_state.get("cash_dual_clock_phase", "routes"))
    action = command["action"]
    if action == "discover_keepsake":
        mentor = mentor_for_step(3)
        pending = normalise_keepsake_ids(
            st.session_state.get("cash_game_pending_keepsakes")
        )
        if mentor.keepsake_id not in {
            *_cash_game_owned_keepsakes(),
            *pending,
        }:
            st.session_state["cash_game_pending_keepsakes"] = [
                *pending,
                mentor.keepsake_id,
            ]
        _set_cash_dual_clock_feedback(
            tone="success",
            title="物品栏新增｜双轨校准尺",
            message=(
                "你发现了桌沿不属于装饰的一段刻度。真正的过关，不只发生在"
                "系统允许继续的时候。"
            ),
        )
        st.session_state["_wfz_cash_dual_clock_draft_status"] = "accepted"
        st.rerun()
        return

    expected_action = {
        "routes": "submit_routes",
        "hypothesis": "submit_hypothesis",
        "orders": "submit_orders",
        "door": "open_door",
    }.get(phase)
    if action != expected_action:
        _set_cash_dual_clock_feedback(
            tone="error",
            title="操作顺序已经过期",
            message="请按当前调查桌显示的阶段重新操作，已完成内容不会丢失。",
        )
        st.session_state["_wfz_cash_dual_clock_draft_status"] = "rejected"
        st.rerun()
        return

    if action == "open_door":
        if not st.session_state.get(
            "cash_investigation_orders_unlocked", False
        ):
            _set_cash_dual_clock_feedback(
                tone="warning",
                title="门禁拒绝了这份调查令",
                message="三条调查路径尚未全部核验，不能提前进入证据室。",
            )
            st.rerun()
            return
        st.session_state["cash_case_last_explanation"] = str(
            question["explanation"]
        )
        # Returning from Stage 4 to re-read the signed orders must not erase
        # an office search already completed on this browser.
        st.session_state.setdefault(
            "cash_evidence_attempt_index",
            int(st.session_state.get("cash_case_attempt_index", 0)),
        )
        st.session_state.setdefault("cash_discovered_document_ids", [])
        _queue_cash_game_keepsake_reward(3, "investigation")
        return

    evaluation: Mapping[str, object]
    if action == "submit_routes":
        evaluation = evaluate_cash_clock_bins(
            question, raw_command, revision  # type: ignore[arg-type]
        )
        clean_payload = evaluation.get("clean_payload", {})
        bins = (
            clean_payload.get("bins", {})
            if isinstance(clean_payload, Mapping)
            else {}
        )
        accepted = set(evaluation.get("accepted", []))
        st.session_state["_wfz_cash_dual_clock_placements_routes"] = {
            event_id: target_id
            for event_id, target_id in bins.items()
            if event_id in accepted
        }
        if evaluation["complete"]:
            st.session_state["cash_clock_assignment_unlocked"] = True
            st.session_state["cash_dual_clock_phase"] = "hypothesis"
    elif action == "submit_hypothesis":
        evaluation = evaluate_cash_gap_hypothesis(
            question, raw_command, revision  # type: ignore[arg-type]
        )
        clean_payload = evaluation.get("clean_payload", {})
        hypothesis_id = (
            clean_payload.get("hypothesis_id")
            if isinstance(clean_payload, Mapping)
            else None
        )
        st.session_state["_wfz_cash_dual_clock_placements_hypothesis"] = (
            {"profit-cash-gap": hypothesis_id}
            if evaluation["complete"] and isinstance(hypothesis_id, str)
            else {}
        )
        if evaluation["complete"]:
            st.session_state["cash_gap_hypothesis_unlocked"] = True
            st.session_state["cash_dual_clock_phase"] = "orders"
    else:
        evaluation = evaluate_cash_investigation_orders(
            question, raw_command, revision  # type: ignore[arg-type]
        )
        clean_payload = evaluation.get("clean_payload", {})
        pockets = (
            clean_payload.get("pockets", {})
            if isinstance(clean_payload, Mapping)
            else {}
        )
        discarded = (
            clean_payload.get("discarded", [])
            if isinstance(clean_payload, Mapping)
            else []
        )
        accepted = set(evaluation.get("accepted", []))
        accepted_placements = {
            order_id: pocket_id
            for pocket_id, order_id in pockets.items()
            if order_id in accepted
        }
        if "management_promise" in accepted and (
            isinstance(discarded, list)
            and "management_promise" in discarded
        ):
            accepted_placements["management_promise"] = "discarded"
        st.session_state["_wfz_cash_dual_clock_placements_orders"] = (
            accepted_placements
        )
        if evaluation["complete"]:
            st.session_state["cash_investigation_orders_unlocked"] = True
            st.session_state["cash_dual_clock_phase"] = "door"

    is_complete = bool(evaluation["complete"])
    _set_cash_dual_clock_feedback(
        tone="success" if is_complete else "warning",
        title=(
            "核验通过｜下一段调查已解锁"
            if is_complete
            else "只退回有矛盾的材料"
        ),
        message=str(evaluation["feedback"]),
    )
    st.session_state["_wfz_cash_dual_clock_draft_status"] = (
        "accepted" if is_complete else "replace"
    )
    if is_complete:
        st.session_state["cash_dual_clock_revision"] = min(
            revision + 1, 100
        )
    st.rerun()


def _render_cash_practice_node(player_name: str) -> None:
    """Render a playable dual-clock scene instead of Streamlit form widgets."""
    _initialise_cash_dual_clock_scene()
    attempt_index = int(st.session_state.get("cash_case_attempt_index", 0))
    question = build_cash_timing_question(attempt_index)
    state = _cash_dual_clock_public_state(question, player_name)
    with st.container(key="cash_dual_clock_scene"):
        try:
            result = render_cash_dual_clock_game(
                state=state,
                question_id=question["question_id"],
                revision=int(
                    st.session_state.get("cash_dual_clock_revision", 0)
                ),
                key=f"wfz_cash_dual_clock_game_{question['question_id']}",
                draft_storage_key=(
                    f"wfz.cash-dual-clock.v1:{question['question_id']}"
                ),
                on_command_change=lambda: None,
            )
        except (ValueError, st.errors.StreamlitAPIException) as error:
            if "is not registered" not in str(error):
                raise
            # Streamlit's isolated tester can reset the v2 component registry.
            return

    raw_command = getattr(result, "command", None)
    if raw_command is None and isinstance(result, Mapping):
        raw_command = result.get("command")
    if raw_command is not None:
        _process_cash_dual_clock_command(question, raw_command)


def render_game_hub_page() -> None:
    """Render the prologue and all nine scenes on one canonical game page."""
    apply_product_theme()
    apply_cash_game_theme()
    mission_completed_in_session = (
        st.session_state.get("historical_game_mission_completed")
        == HISTORICAL_MISSION_ID
    )
    active_player_name = _normalise_game_player_name(
        st.session_state.get("game_player_name", "")
    )
    stage = str(st.session_state.get("cash_case_stage", "briefing"))
    identity_required = bool(
        st.session_state.get("cash_identity_required", False)
    )
    overlay = str(st.session_state.get("_wfz_cash_game_overlay", ""))
    player_name = active_player_name or "调查员"
    honour_record = _sync_honour_archive_record(
        player_name,
        completed=mission_completed_in_session,
    )
    should_restore_honour = (
        honour_record is not None
        and not identity_required
        and overlay not in {"rename", "reset", "reward"}
        and (not active_player_name or stage == "migration_completed")
    )
    if should_restore_honour and honour_record is not None:
        # The honour record is the durable proof that this browser completed
        # the case. An explicit replay/reset must remain on its chosen scene.
        player_name = honour_record["player_name"]
        st.session_state["game_player_name"] = player_name
        st.session_state["cash_case_stage"] = "migration_completed"
        st.session_state["historical_game_mission_completed"] = (
            HISTORICAL_MISSION_ID
        )
        stage = "migration_completed"
    final_mentor = mentor_for_step(9)
    if (
        mission_completed_in_session
        and stage == "migration_completed"
        and final_mentor.keepsake_id not in _cash_game_owned_keepsakes()
    ):
        st.session_state["cash_game_keepsakes"] = [
            *_cash_game_owned_keepsakes(),
            final_mentor.keepsake_id,
        ]
        st.session_state["_wfz_cash_game_reward_step"] = 9
        st.session_state["_wfz_cash_game_reward_next_stage"] = (
            "migration_completed"
        )
        st.session_state["_wfz_cash_game_overlay"] = "reward"
        overlay = "reward"
    has_player = bool(
        str(st.session_state.get("game_player_name", "")).strip()
    ) and not identity_required
    with st.container(key="cash_game_shell"):
        # Everything after choosing “消失的现金” belongs to this game screen.
        # The name form and rules are the playable prologue, not a web intro.
        if not has_player:
            _show_cash_game_stage(
                1,
                "剧情进入｜建立调查身份",
                "在案件现场为故事里的自己取一个名字。",
                "如果你只想猜答案，这起案件可能比你先看穿你。",
                prologue=True,
            )
        else:
            step_number, title, subtitle, taunt = _cash_game_scene_meta(stage)
            _show_cash_game_stage(step_number, title, subtitle, taunt)
            _render_cash_game_controls(stage)
        with st.container(key="cash_game_scene_content"):
            # The browser page never scrolls. Dense clues scroll only inside
            # this scene viewport while the case HUD remains fixed above it.
            if has_player and overlay == "reward":
                _render_cash_game_reward_overlay(player_name)
            elif has_player and overlay in {"rename", "reset"}:
                _render_cash_game_control_overlay(player_name)
            elif not has_player:
                _render_cash_teaching_node()
            else:
                player_name = str(st.session_state["game_player_name"]).strip()
                if (
                    not overlay
                    and _cash_game_scene_meta(stage)[0]
                    not in {3, 4, 5, 6, 7, 8}
                ):
                    _render_cash_hidden_keepsake_hotspot(
                        _cash_game_scene_meta(stage)[0]
                    )
                if stage == "briefing":
                    _render_cash_teaching_node()
                elif stage in {"practice", "timing_completed", "completed"}:
                    _render_cash_practice_node(player_name)
                elif stage == "investigation":
                    _render_cash_investigation_node(player_name)
                elif stage == "reading":
                    _render_cash_reading_node(player_name)
                elif stage == "cross_check":
                    _render_cash_cross_check_node(player_name)
                elif stage in {"evidence", "evidence_completed"}:
                    _render_cash_evidence_node(player_name)
                elif stage in {"defense", "defense_failed", "case_completed"}:
                    _render_cash_defense_node(player_name)
                elif stage == "migration":
                    _render_cash_migration_node(player_name)
                elif stage == "migration_completed":
                    _render_cash_honour_node(player_name)
                else:
                    st.session_state["cash_case_stage"] = "briefing"
                    st.warning("案件档案已校正｜正在返回 01 现场。")
                    st.rerun()
        st.markdown(
            """
            <div class="wfz-game-shell-footer">
                本案用于训练金融研究判断，不预测股价，也不构成投资建议。
                当前案件画面固定为一屏；材料较多时，仅案卷内部滚动。
                01—09 均属于同一案件；只有第 09 幕迁移调查会暂时离开。
            </div>
            """,
            unsafe_allow_html=True,
        )


def _render_cash_migration_node(player_name: str) -> None:
    """Render the one deliberate bridge from the game to real research."""
    _show_cash_visual_stage(
        9,
        "拒绝用明天解释今天",
        "进入真实历史研究区，冻结当时可见的信息；这一幕不再提供答案按钮。",
        scene_label="OPEN INVESTIGATION",
    )
    mission = HISTORICAL_GAME_MISSION
    with st.container(border=True):
        st.markdown(f"#### 调查员 {escape(player_name)}的新委托")
        st.markdown(f"**案卷：{mission['case_file']}**")
        st.write(mission["question"])
        st.caption(
            f"调查区间：{mission['window_start'].isoformat()} — "
            f"{mission['window_end'].isoformat()}。请离开案件，在真实研究"
            "工具中找到能够冻结信息截止线的入口，再比较相邻日期；"
            "系统不会替你标出正确工具或答案。"
        )
    st.info(
        "这是首案唯一一次跨模块开放调查。它考查证据时钟、行情时钟"
        "和因果边界，不考股价预测，也不扣除三次容错机会。"
    )
    if st.button(
        "签收外勤任务｜离开案件",
        type="primary",
        width="stretch",
        key="start_historical_game_mission",
    ):
        _start_historical_game_mission()


def _render_cash_honour_node(player_name: str) -> None:
    """Render the durable device-local Honour Archive after Scene 09."""
    completed_in_session = (
        st.session_state.get("historical_game_mission_completed")
        == HISTORICAL_MISSION_ID
        and st.session_state.get("cash_case_stage") == "migration_completed"
    )
    honour_record = _sync_honour_archive_record(
        player_name,
        completed=completed_in_session,
    )
    if honour_record is None:
        st.warning("荣誉档案尚未解锁。完成真实历史迁移调查后才能封存首案。")
        if st.button(
            "返回当前现场",
            type="primary",
            width="stretch",
            key="return_from_locked_honour",
        ):
            _switch_page("game")
        return
    player_name = honour_record["player_name"]
    st.session_state["game_player_name"] = player_name
    st.session_state["cash_case_stage"] = "migration_completed"
    st.session_state["historical_game_mission_completed"] = (
        HISTORICAL_MISSION_ID
    )
    st.markdown(
        build_honour_archive_html(honour_record),
        unsafe_allow_html=True,
    )
    storage_status = st.session_state.get("_wfz_honour_storage_status")
    if storage_status == "unavailable":
        st.warning(
            "当前浏览器禁止本地存储，本次档案只保留到页面会话结束；"
            "这不会影响你下载荣誉海报。"
        )
    else:
        st.caption(
            "位次来自当前浏览器保存的通关记录，不按用户名或 IP 合并，"
            "也不是全站排行榜；荣誉编号保留六位格式，例如 000001。"
        )
    st.markdown("#### 你也想发抖音吗？")
    st.write(
        "这次不用截图拼接：下面是内容完整的 9:16 竖版预览，"
        "点击按钮即可生成 1080 × 1920 PNG。"
    )
    _HONOUR_POSTER(
        data=build_honour_poster_payload(honour_record),
        key=(
            "wfz_honour_poster_"
            f"{FIRST_CASE_HONOUR_PREFIX}_{honour_record['honour_number']}"
        ),
    )


def render_research_terminal_page() -> None:
    """Render the primary entry page for real-company research tools."""
    apply_product_theme()
    show_product_identity()
    show_chinese_user_guide()

    show_home_value_proposition()
    show_home_capabilities()
    if st.button(
        "进入研究工具导航｜按任务查看全部功能",
        width="stretch",
        key="home_to_research_workspace",
    ):
        _switch_page("workspace")

    st.markdown(
        '<div class="wfz-section-label">'
        "开始研究 · START RESEARCH"
        "</div>",
        unsafe_allow_html=True,
    )
    st.header("输入公司名称或股票代码")
    st.write(
        "点击“开始研究”后，系统会核验上市公司身份，并直接生成"
        "一页式研究结论；结论连接官方披露、年报证据与历史市场数据。"
        "普通功能不依赖付费AI额度。"
    )
    _render_company_search(
        key_prefix="home",
        navigate_on_success=True,
        navigate_target="comprehensive",
        auto_run_comprehensive=True,
    )
    discovery_columns = st.columns(3)
    if discovery_columns[0].button(
        "打开每日涨停板观察台",
        type="primary",
        width="stretch",
        key="home_to_limit_up_board",
    ):
        _switch_page("limit_up")
    if discovery_columns[1].button(
        "打开自选股研究任务队列",
        width="stretch",
        key="home_to_market_radar",
    ):
        _switch_page("radar")
    if discovery_columns[2].button(
        "打开横向比较工作台",
        width="stretch",
        key="home_to_cross_company_comparison",
    ):
        _switch_page("comparison")
    st.caption(
        "还没有确定单一研究对象？先查看公开涨停股池，"
        "输入最多5个股票代码比较市场异动，或使用已核验年报做"
        "共同年度横向比较。"
    )

    st.divider()
    show_home_research_scope()

    st.divider()
    _render_local_research_hub()

    st.markdown(
        '<div class="wfz-section-label">'
        "研究流程 · RESEARCH WORKFLOW"
        "</div>",
        unsafe_allow_html=True,
    )
    st.markdown(
        "**识别公司 → 获取官方资料 → 核验数据 → Python计算 → "
        "Agent质疑 → 结合市场表现 → 生成研究结果**"
    )
    st.caption(
        "第一阶段覆盖中国沪、深、北交所上市公司；"
        "本产品不预测短期涨跌，也不提供买卖建议。"
    )
    show_product_footer()


def _research_case_write_ready() -> bool:
    """Require a completed browser read before any durable case mutation."""
    return bool(st.session_state.get(RESEARCH_CASE_HYDRATED_KEY, False)) and (
        st.session_state.get(RESEARCH_CASE_STORAGE_STATUS_KEY) != "invalid"
        and RESEARCH_CASE_PENDING_SESSION_KEY not in st.session_state
    )


def _render_research_case_storage_notice() -> None:
    """Expose persistence and stale-tab failures instead of hiding them."""
    status = st.session_state.get(RESEARCH_CASE_STORAGE_STATUS_KEY, "pending")
    if status == "pending":
        st.info("正在读取这台设备保存的研究案件，请稍候片刻。")
    elif status == "unavailable":
        st.warning(
            "当前浏览器无法使用本机存储。本次研究仍可继续，但关闭页面后"
            "可能无法恢复；系统不会假装已经永久保存。"
        )
    elif status == "invalid":
        st.error(
            "检测到无法安全读取的本机案件档案。为防止覆盖原数据，"
            "当前已暂停写入；原始档案不会被自动删除。"
        )
    conflict = st.session_state.pop("_wfz_research_case_conflict", None)
    if isinstance(conflict, str) and conflict:
        st.warning(conflict)


def _research_case_display_label(case: Mapping[str, object]) -> str:
    company = case.get("company", {})
    scope = case.get("scope", {})
    mode = (
        f"历史 {scope.get('as_of_date', '')}"
        if scope.get("mode") == "historical"
        else "当前"
    )
    return (
        f"{company.get('name', '待核验公司')}｜"
        f"{company.get('canonical_code', '')}｜{mode}案件"
    )


def _activate_research_case_from_workspace(
    store: Mapping[str, object],
    case: Mapping[str, object],
) -> None:
    """Activate one case and hand its company identity to existing tools."""
    updated = _reduce_research_case_command(
        store,
        "activate",
        case_id=case["case_id"],
    )
    _stage_research_case_store(
        updated,
        base_store_revision=int(store["store_revision"]),
    )
    company_data = case["company"]
    company = build_company_identity(
        str(company_data["code"]),
        str(company_data["name"]),
    )
    _store_selected_company(company)


def _render_research_case_brief(case: Mapping[str, object]) -> None:
    """Answer the user's five core questions before showing any tool menu."""
    company = case["company"]
    scope = case["scope"]
    questions = case["questions"]
    completed_questions = sum(
        question.get("status") != "not_started"
        for question in questions.values()
    )
    mode_label = "历史时点" if scope["mode"] == "historical" else "当前研究"
    st.markdown(
        '<div class="wfz-section-label">'
        "当前研究案件 · ACTIVE RESEARCH CASE"
        "</div>",
        unsafe_allow_html=True,
    )
    st.markdown(
        f"## {company['name']}｜{company['canonical_code']}"
    )
    summary_columns = st.columns(4)
    summary_columns[0].metric("案件模式", mode_label)
    summary_columns[1].metric("研究截止日期", scope["effective_market_date"])
    summary_columns[2].metric("专题进度", f"{completed_questions} / 5")
    summary_columns[3].metric("已收证据", len(case["evidence"]))
    st.caption(
        f"案件状态：{case['readiness']}｜最后更新：{case['updated_at']}｜"
        "所有结论必须保留证据引用；空白不代表问题不存在。"
    )

    brief = case["case_brief"]
    with st.container(border=True):
        st.markdown("### 01｜当前最值得核验的问题是什么")
        st.write(
            brief["primary_question"]
            or "尚未形成主问题。先运行综合研究，让系统把分散资料压缩成一项可核验的问题。"
        )

    left, right = st.columns(2)
    with left.container(border=True):
        st.markdown("### 02｜已经有什么证据")
        evidence_summary = brief["evidence"]["summary"]
        st.write(evidence_summary or "尚未写入可引用证据。")
        st.caption(
            f"引用 {len(brief['evidence']['evidence_ids'])} 条证据、"
            f"{len(brief['evidence']['artifact_ids'])} 份研究产物。"
        )
    with right.container(border=True):
        st.markdown("### 03｜哪些证据互相矛盾")
        contradictions = brief["contradictions"]
        if contradictions:
            for item in contradictions:
                st.write(f"- {item['summary']}")
        else:
            st.write(
                "尚未形成经交叉核验的矛盾记录。这里为空不等于证据彼此一致。"
            )

    left, right = st.columns(2)
    with left.container(border=True):
        st.markdown("### 04｜还有什么未知")
        unknowns = brief["unknowns"]
        if unknowns:
            for item in unknowns:
                st.write(f"- {item['summary']}")
        else:
            st.write("尚未登记未知事项；需要先完成证据覆盖检查。")
    with right.container(border=True):
        st.markdown("### 05｜下一步应该验证什么")
        next_action = brief["next_action"]
        st.write(next_action["action"] or "先运行综合研究，建立第一条核验路径。")
        if next_action["reason"]:
            st.caption(next_action["reason"])
        target = _RESEARCH_CASE_MODULE_PAGES.get(next_action["module"])
        if target and st.button(
            "进入下一项核验",
            type="primary",
            width="stretch",
            key=f"case_next_action_{case['case_id']}_{target}",
        ):
            _switch_page(target)

    with st.expander("查看五条专题研究泳道", expanded=False):
        for key, label in _RESEARCH_CASE_QUESTION_LABELS.items():
            question = questions[key]
            st.markdown(f"**{label}｜{question['status']}**")
            st.write(question["summary"] or "尚未开始。")
            if question["next_action"]:
                st.caption(f"下一步：{question['next_action']}")


def _render_saved_public_financial_history(case: Mapping[str, object]) -> None:
    artifacts = [a for a in case["artifacts"] if a["module"] == "financial_trend"
                 and a["payload"].get("status") == "public_unverified"]
    if not artifacts:
        return
    with st.expander(f"已保存的公开财务候选（{len(artifacts)}份）"):
        st.caption("每份案件记录只保留最近两年紧凑数据。这里是当时保存的候选，不会自动当作今天的新结果；完整六年数据需在趋势页下载。")
        for artifact in reversed(artifacts[-5:]):
            payload = artifact["payload"]
            st.markdown(f"**{artifact['title']}**")
            st.caption(f"取数时间：{payload.get('fetched_at', '未记录')}")
            points = payload.get("points")
            try:
                if not isinstance(points, list) or not 1 <= len(points) <= 2:
                    raise ValueError("缺少紧凑年度数据")
                rows = _public_financial_display_rows({"points": points})
            except (ValueError, TypeError, KeyError):
                st.warning("记录字段不完整，请重新获取；原档案没有被修改。")
                continue
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", column_config=_public_financial_column_config())
            st.download_button("下载此份已保存财务候选", json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False),
                file_name=f"{case['company']['code']}_saved_public_financial.json", mime="application/json", key=f"saved_public_{artifact['artifact_id']}")
        if len(artifacts) > 5:
            st.caption("页面显示最近五份，其余保留在完整案件中。")


def _render_saved_financial_comparisons(case: Mapping[str, object]) -> None:
    """Read bounded historical analysis receipts without fetching new data."""
    artifacts = [a for a in case["artifacts"] if a["module"] == "financial_snapshot"
                 and a["payload"].get("schema") == "public-financial-reconciliation-artifact.v1"]
    if not artifacts:
        return
    with st.expander(f"已保存的两源财务对照（{len(artifacts)}份）"):
        st.caption("这里保留当时的对照记录，不代表当前最新数据或人工复核结论；完整案件导出也包含这些分析产物。")
        labels = {"amount_close": "金额接近，口径待核验", "amount_difference": "金额差异待追查", "not_comparable": "数据不足"}
        for artifact in reversed(artifacts[-5:]):
            payload = artifact["payload"]
            st.markdown(f"**{artifact['title']}**")
            st.caption(f"保存时间：{artifact['generated_at']}｜公开源取数：{payload.get('public_fetched_at', '未记录')}")
            _render_comparison_input_provenance(payload)
            rows = payload.get("rows", [])
            if not isinstance(rows, list) or len(rows) != 5 or any(not isinstance(row, Mapping) for row in rows):
                st.warning("旧对照记录结构不完整，请重新生成；原档案未修改。")
                continue
            st.dataframe(pd.DataFrame([{"指标": row.get("label"),
                "公开值（元）": row.get("public_yuan"), "年报候选（元）": row.get("annual_candidate_yuan"),
                "差额（元）": row.get("difference_yuan"), "记录状态": labels.get(row.get("status"), "状态待核对")}
                for row in rows]), hide_index=True, width="stretch")
            for row in rows:
                _render_official_restatement_explanation(row, payload)
            st.download_button("下载此份已保存对照", json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False),
                file_name=f"{case['company']['code']}_saved_comparison.json", mime="application/json", key=f"saved_compare_{artifact['artifact_id']}")
        if len(artifacts) > 5:
            st.caption("页面显示最近五份；较早记录仍保留在完整案件导出中。")
        if case["scope"]["mode"] == "current" and st.button("回到年报核验继续", key=f"saved_comparison_continue_{case['case_id']}", width="stretch"):
            _store_selected_company(build_company_identity(case["company"]["code"], case["company"]["name"]))
            _switch_page("financial_snapshot")


def _research_case_export_gaps(case: Mapping[str, object]) -> list[str]:
    """Explain the deterministic formal-export gate in user language."""
    gaps: list[str] = []
    if not case.get("artifacts"):
        gaps.append("至少需要一份经过校验的研究产物")

    questions = case.get("questions", {})
    if isinstance(questions, Mapping):
        missing_lanes = [
            label
            for key, label in _RESEARCH_CASE_QUESTION_LABELS.items()
            if not isinstance(questions.get(key), Mapping)
            or questions[key].get("status") == "not_started"
        ]
        if missing_lanes:
            gaps.append("尚未启动的专题：" + "、".join(missing_lanes))
        review_lanes = [
            label
            for key, label in _RESEARCH_CASE_QUESTION_LABELS.items()
            if isinstance(questions.get(key), Mapping)
            and questions[key].get("status") == "needs_human_review"
        ]
        if review_lanes:
            gaps.append("仍待人工复核的专题：" + "、".join(review_lanes))
        incomplete_blocked_lanes = [
            label
            for key, label in _RESEARCH_CASE_QUESTION_LABELS.items()
            if isinstance(questions.get(key), Mapping)
            and questions[key].get("status") == "blocked"
            and (
                not str(questions[key].get("summary", "")).strip()
                or not str(questions[key].get("next_action", "")).strip()
            )
        ]
        if incomplete_blocked_lanes:
            gaps.append(
                "阻塞专题尚未说明证据缺口与下一步："
                + "、".join(incomplete_blocked_lanes)
            )
        lane_statuses = [
            questions[key].get("status")
            for key in _RESEARCH_CASE_QUESTION_LABELS
            if isinstance(questions.get(key), Mapping)
        ]
        if lane_statuses and all(status == "blocked" for status in lane_statuses):
            gaps.append("五个专题不能全部阻塞；至少需要推进一项专题研究")

    brief = case.get("case_brief", {})
    if isinstance(brief, Mapping):
        if not str(brief.get("primary_question", "")).strip():
            gaps.append("尚未形成当前最值得核验的问题")
        evidence = brief.get("evidence", {})
        if not isinstance(evidence, Mapping) or not str(
            evidence.get("summary", "")
        ).strip():
            gaps.append("尚未形成带引用的证据摘要")
        case_evidence_ids = {
            item.get("evidence_id")
            for item in case.get("evidence", [])
            if isinstance(item, Mapping)
            and isinstance(item.get("evidence_id"), str)
        }
        brief_evidence_ids = (
            evidence.get("evidence_ids", [])
            if isinstance(evidence, Mapping)
            else []
        )
        if not isinstance(brief_evidence_ids, list) or not any(
            isinstance(evidence_id, str)
            and evidence_id in case_evidence_ids
            for evidence_id in brief_evidence_ids
        ):
            gaps.append("至少需要一条通过案件契约校验且可追溯来源的证据引用")
        next_action = brief.get("next_action", {})
        if not isinstance(next_action, Mapping) or not str(
            next_action.get("action", "")
        ).strip():
            gaps.append("尚未登记下一步核验行动")

    if any(
        item.get("review_status") == "pending"
        for collection in ("artifacts", "evidence", "hypotheses")
        for item in case.get(collection, [])
        if isinstance(item, Mapping)
    ):
        gaps.append("仍有产物、证据或研究假设等待人工复核")
    return gaps


def _render_research_case_export(case: Mapping[str, object]) -> None:
    """Offer a formal, bounded workpaper only after the canonical gate opens."""
    with st.container(border=True):
        st.markdown("### 完整研究工作底稿")
        st.write(
            "这里导出的不是另一份摘要，而是当前研究案件的完整快照："
            "五问、证据、矛盾、未知、假设、页码、复核状态、分析产物和"
            "审计日志会保留在同一份底稿中。"
        )
        if case.get("readiness") != "ready_to_export":
            st.button(
                "案件完整后开放正式底稿导出",
                disabled=True,
                width="stretch",
                key=f"case_export_locked_{case['case_id']}",
            )
            gaps = _research_case_export_gaps(case)
            if gaps:
                st.caption("当前还需要：" + "；".join(gaps) + "。")
            st.info(
                "系统不会把未完成案件包装成正式底稿。你仍可继续使用"
                "下方专项工具补证。"
            )
            return

        try:
            workpaper = build_research_case_workpaper(case)
            workpaper_json = serialise_research_case_workpaper(workpaper)
            workpaper_html = render_research_case_workpaper_html(workpaper)
        except (ResearchCaseWorkpaperError, ResearchCaseValidationError) as error:
            st.error(f"正式底稿生成失败：{error}")
            return

        company = case["company"]
        file_stem = (
            f"WFZ_{company['code']}_{case['scope']['effective_market_date']}_"
            f"研究案件_r{case['revision']}"
        )
        st.success(
            "案件已通过完整性门槛。下载内容保留来源与人工复核状态，"
            "不嵌入源PDF，也不把AI摘要自动视为事实。"
        )
        json_column, html_column = st.columns(2)
        json_column.download_button(
            "下载完整底稿（JSON）",
            data=workpaper_json,
            file_name=f"{file_stem}.json",
            mime="application/json",
            width="stretch",
            key=f"case_export_json_{case['case_id']}_{case['revision']}",
        )
        html_column.download_button(
            "下载可阅读底稿（HTML）",
            data=workpaper_html,
            file_name=f"{file_stem}.html",
            mime="text/html",
            width="stretch",
            key=f"case_export_html_{case['case_id']}_{case['revision']}",
        )


def render_research_workspace_page() -> None:
    """Make one research case the front door to all specialist tools."""
    apply_product_theme()
    _sync_research_case_store()
    show_compact_page_header(
        "研究案件工作台 · RESEARCH CASE WORKSPACE",
        "一个公司，一份持续更新的证据底稿",
        "输入公司后，先回答最值得核验的问题、已有证据、证据矛盾、"
        "未知事项和下一步行动；专项工具只负责向同一案件补充证据。",
    )
    _render_research_case_storage_notice()

    store = _research_case_store_snapshot()
    cases = store["cases"]
    active_case = _active_research_case(store)
    active_company = _selected_company()

    if cases:
        case_options = {
            _research_case_display_label(case): case
            for case in cases.values()
            if case["lifecycle"] == "active"
        }
        if case_options:
            selected_label = st.selectbox(
                "切换本机研究案件",
                options=list(case_options),
                index=(
                    list(case_options.values()).index(active_case)
                    if active_case in case_options.values()
                    else 0
                ),
                key="workspace_case_switcher",
            )
            selected_case = case_options[selected_label]
            if (
                active_case is not None
                and selected_case["case_id"] != active_case["case_id"]
                and st.button(
                    "切换到所选案件",
                    width="stretch",
                    disabled=not _research_case_write_ready(),
                    key="workspace_activate_case",
                )
            ):
                try:
                    _activate_research_case_from_workspace(store, selected_case)
                except (
                    ResearchCaseCapacityError,
                    ResearchCaseConflictError,
                    ResearchCaseValidationError,
                ) as error:
                    st.error(f"案件切换失败：{error}")
                else:
                    st.rerun()

    if active_case is not None:
        _render_research_case_brief(active_case)
        _render_saved_public_financial_history(active_case)
        _render_saved_financial_comparisons(active_case)
        _render_research_case_export(active_case)
        case_company = active_case["company"]
        if (
            active_company is None
            or active_company["canonical_code"]
            != case_company["canonical_code"]
        ):
            _store_selected_company(
                build_company_identity(
                    str(case_company["code"]),
                    str(case_company["name"]),
                )
            )
    else:
        st.info(
            "尚未建立研究案件。先输入公司名称或股票代码；创建后，"
            "后续综合研究与专项核验会回到同一份案件。"
        )

    searched_company = _render_company_search(
        key_prefix="workspace",
        navigate_on_success=False,
    )
    if searched_company is not None:
        active_current_code = (
            active_case.get("company", {}).get("canonical_code")
            if active_case is not None
            and active_case.get("scope", {}).get("mode") == "current"
            else None
        )
        if active_current_code != searched_company["canonical_code"]:
            if st.button(
                f"为 {searched_company['name']} 建立研究案件",
                type="primary",
                width="stretch",
                disabled=not _research_case_write_ready(),
                key=f"workspace_create_case_{searched_company['canonical_code']}",
            ):
                try:
                    updated, _ = _ensure_company_research_case(
                        store,
                        searched_company,
                    )
                    _stage_research_case_store(
                        updated,
                        base_store_revision=int(store["store_revision"]),
                    )
                except (
                    ResearchCaseCapacityError,
                    ResearchCaseConflictError,
                    ResearchCaseValidationError,
                ) as error:
                    st.error(f"案件创建失败：{error}")
                else:
                    st.rerun()

    historical_mission_pending = (
        st.session_state.get("historical_game_mission_id")
        == HISTORICAL_MISSION_ID
        and st.session_state.get("historical_game_mission_completed")
        != HISTORICAL_MISSION_ID
    )
    if historical_mission_pending:
        st.info(
            "开放调查仍在进行：请在专项工具中寻找一项能够冻结过去"
            "信息截止线、并区分证据公开日与行情交易日的工具。"
            "系统不会替你标出入口。"
        )

    with st.expander("打开全部专项研究工具", expanded=active_case is None):
        st.write(
            "推荐主线：**选择标的 → 综合研究 → 发现问题 → 专项核验 → "
            "形成可复核底稿**。工具不是相互独立的产品。"
        )
        for row_start in range(0, len(_RESEARCH_COLLECTIONS), 2):
            workspace_columns = st.columns(2)
            for offset, collection in enumerate(
                _RESEARCH_COLLECTIONS[row_start : row_start + 2]
            ):
                with workspace_columns[offset].container(border=True):
                    st.markdown(f"### {collection['title']}")
                    st.write(collection["description"])
                    st.caption(f"建议顺序：{collection['flow']}。")
                    for label, target in collection["tools"]:
                        if st.button(
                            label,
                            width="stretch",
                            key=f"workspace_to_{target}",
                        ):
                            _switch_page(target)

    st.warning(
        "研究案件组织证据与核验步骤，不生成选股评分，不预测股价，"
        "也不构成买卖建议。"
    )
    show_product_footer()


def _evidence_checkpoint_for(
    company: CompanyIdentity,
) -> Mapping[str, object] | None:
    """Return this company's validated device-local evidence checkpoint."""
    snapshot = _browser_research_snapshot()
    for checkpoint in snapshot["evidence_checkpoints"]:
        if (
            isinstance(checkpoint, Mapping)
            and checkpoint.get("canonical_code")
            == company["canonical_code"]
        ):
            return checkpoint
    return None


def _research_case_evidence_checkpoint_for(
    company: CompanyIdentity,
) -> str | None:
    """Return the checkpoint from the current case selected by writeback."""
    store = _research_case_store_snapshot()
    cases = store.get("cases", {})
    if not isinstance(cases, Mapping):
        return None
    candidates = [
        case
        for case in cases.values()
        if isinstance(case, Mapping)
        and case.get("lifecycle") == "active"
        and case.get("scope", {}).get("mode") == "current"
        and case.get("company", {}).get("canonical_code")
        == company["canonical_code"]
    ]
    if not candidates:
        return None
    chosen = max(candidates, key=lambda item: str(item.get("updated_at", "")))
    tracking = chosen.get("tracking", {})
    checked_at = (
        tracking.get("evidence_checked_at")
        if isinstance(tracking, Mapping)
        else None
    )
    return checked_at if isinstance(checked_at, str) else None


def _show_evidence_delta_review(review: EvidenceDeltaReview) -> None:
    """Render one deterministic disclosure-change result."""
    window = review["window"]
    metric_columns = st.columns(4)
    metric_columns[0].metric("本次官方公告", review["total_count"])
    metric_columns[1].metric("高关注公告", review["high_attention_count"])
    metric_columns[2].metric(
        "财务与业绩",
        review["group_counts"]["财务与业绩"],
    )
    metric_columns[3].metric(
        "治理与风险",
        review["group_counts"]["治理与风险"],
    )

    st.caption(
        f"核验范围：{window['start_date'].isoformat()} 至 "
        f"{window['end_date'].isoformat()}｜模式：{window['mode']}。"
    )
    if window["truncated"]:
        st.warning(
            "上次核验距今超过365天。为控制公开接口请求量，本次只核验最近"
            "365天；更早区间仍是明确的数据缺口。"
        )
    if review["item_limit_reached"]:
        st.warning(
            "本页和下载简报最多保留最近100条公告；总数仍按全部已核验"
            "记录计算。"
        )

    if not review["items"]:
        st.info("本次范围内没有找到通过官方域名校验的公告。")
    else:
        st.subheader("按研究问题归类的证据变化")
        for group, count in review["group_counts"].items():
            if not count:
                continue
            with st.expander(f"{group}｜{count} 条", expanded=group in {
                "财务与业绩",
                "治理与风险",
            }):
                group_items = [
                    item
                    for item in review["items"]
                    if item["evidence_group"] == group
                ]
                for item in group_items[:20]:
                    with st.container(border=True):
                        st.markdown(f"**{item['title']}**")
                        st.caption(
                            f"{item['published_date'].isoformat()}｜"
                            f"{item['delta_status']}｜原类别："
                            f"{item['source_category']}｜关注程度："
                            f"{item['attention']}"
                        )
                        st.link_button(
                            "查看官方原文",
                            item["source_url"],
                        )
                if len(group_items) > 20:
                    st.caption(
                        f"页面先展示20条；下载简报还包含本次保留的其余 "
                        f"{len(group_items) - 20} 条。该类别共核验 {count} 条。"
                    )

    report_html = build_evidence_delta_report_html(review)
    company = review["company"]
    st.download_button(
        "下载证据变化简报（HTML）",
        data=report_html,
        file_name=(
            f"{company['code']}_{company['name']}_证据变化简报_"
            f"{review['generated_on'].isoformat()}.html"
        ),
        mime="text/html",
        width="stretch",
    )


def _write_evidence_delta_to_research_case(
    company: CompanyIdentity,
    review: Mapping[str, object],
) -> None:
    """Write one verified official-announcement window into the same case."""
    if not _research_case_write_ready():
        st.session_state["_wfz_evidence_delta_case_writeback_error"] = (
            "本机案件档案尚未完成读取或上一项更新仍在保存；"
            "为防止覆盖进度，本次公告结果没有写入案件。"
        )
        return

    original_store = _research_case_store_snapshot()
    try:
        working_store, case = _ensure_company_research_case(
            original_store,
            company,
        )
        emitted_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        patch = build_evidence_delta_research_case_patch(
            case,
            review,
            emitted_at=emitted_at,
        )
        has_written_evidence = bool(patch.get("evidence"))
        already_applied = patch["patch_id"] in case["applied_patch_ids"]
        updated_store = _reduce_research_case_command(
            working_store,
            "apply_patch",
            patch=patch,
        )
        if updated_store != original_store:
            _stage_research_case_store(
                updated_store,
                base_store_revision=int(original_store["store_revision"]),
            )
    except (
        KeyError,
        TypeError,
        ValueError,
        ResearchCaseCapacityError,
        ResearchCaseConflictError,
        ResearchCaseValidationError,
    ) as error:
        st.session_state["_wfz_evidence_delta_case_writeback_error"] = str(
            error
        )
        return

    if already_applied:
        message = "这次公告窗口已经存在于同一份研究案件，没有重复写入。"
    elif has_written_evidence:
        message = (
            "官方公告增量已写入同一份研究案件；标题分类只安排阅读优先级，"
            "不会被当成利好、利空或价格判断。"
        )
    else:
        message = (
            "本次空窗口已作为待核验状态写入研究案件；"
            "系统没有把“未取得公告”伪装成“期间没有事项”。"
        )
    st.session_state["_wfz_evidence_delta_case_writeback_notice"] = message


def render_evidence_delta_page() -> None:
    """Compare official disclosures with a device-local research checkpoint."""
    apply_product_theme()
    _sync_research_case_store()
    show_compact_page_header(
        "03 / 证据增量 · EVIDENCE DELTA",
        "证据增量 Agent",
        "再次研究同一家公司时，只核验上次检查后出现的官方披露，并把"
        "变化归入财务、经营、资本运作和治理风险等研究问题。",
    )
    _render_research_case_storage_notice()
    case_error = st.session_state.pop(
        "_wfz_evidence_delta_case_writeback_error",
        None,
    )
    if isinstance(case_error, str) and case_error:
        st.error(f"写入研究案件失败：{case_error}")
    case_notice = st.session_state.pop(
        "_wfz_evidence_delta_case_writeback_notice",
        None,
    )
    if isinstance(case_notice, str) and case_notice:
        st.success(case_notice)
    company = _selected_company()
    if company is None:
        st.warning("请先选择要持续跟踪的上市公司。")
        company = _render_company_search(
            key_prefix="evidence_delta",
            navigate_on_success=False,
        )
    if company is None:
        show_product_footer()
        return

    _show_company_banner(company)
    checkpoint = _evidence_checkpoint_for(company)
    browser_checked_at = (
        checkpoint.get("evidence_checked_at")
        if checkpoint is not None
        else None
    )
    case_checked_at = _research_case_evidence_checkpoint_for(company)
    has_case_for_company = any(
        isinstance(case, Mapping)
        and case.get("lifecycle") == "active"
        and case.get("scope", {}).get("mode") == "current"
        and case.get("company", {}).get("canonical_code")
        == company["canonical_code"]
        for case in _research_case_store_snapshot().get("cases", {}).values()
    )
    if has_case_for_company:
        checked_at = case_checked_at
        checkpoint_source = "研究案件"
    elif _research_case_write_ready():
        # A newly created case must establish its own auditable baseline.
        # A legacy browser-only checkpoint cannot silently become case data.
        checked_at = None
        checkpoint_source = "新研究案件"
    else:
        checked_at = browser_checked_at
        checkpoint_source = "当前浏览器"
    today = _utc_today()
    window = build_evidence_window(
        checked_at,
        as_of_date=today,
    )
    if checked_at:
        st.success(f"{checkpoint_source}上次证据核验时间：{checked_at}")
        st.caption(
            "为了避免漏掉上次核验当天晚些时候发布的公告，本次会重新包含"
            "该日期，并把这些记录标为“同日待复核”。"
        )
    else:
        st.info(
            f"{checkpoint_source}还没有这家公司的证据基准。"
            "首次运行会核验最近30天，"
            "成功写入案件后会自动成为下次比较起点。"
        )
        if browser_checked_at and _research_case_write_ready():
            st.caption(
                "检测到旧版浏览器检查点，但它没有案件审计记录。"
                "为避免静默跳过公告，新研究案件会重新建立最近30天基准。"
            )

    notice = st.session_state.pop("_wfz_evidence_checkpoint_notice", None)
    if isinstance(notice, str):
        st.success(notice)

    result_key = f"_wfz_evidence_delta_result_{company['canonical_code']}"
    if st.button(
        "核验上次研究后的官方证据",
        type="primary",
        width="stretch",
        key=f"run_evidence_delta_{company['canonical_code']}",
    ):
        st.session_state.pop(result_key, None)
        try:
            with st.spinner("正在按时间窗口核验官方公告……"):
                announcements = load_company_announcements(
                    company["code"],
                    window["start_date"].isoformat(),
                    window["end_date"].isoformat(),
                )
                review = build_evidence_delta_review(
                    company,
                    announcements.to_dict("records"),
                    window=window,
                    generated_on=today,
                )
                del announcements
                gc.collect()
        except (DataSourceError, ValueError) as error:
            st.error(f"官方公告源本次未完成核验：{error}")
            st.info("系统不会用新闻摘要、历史缓存或AI猜测填补这次失败。")
        else:
            st.session_state[result_key] = review
            _write_evidence_delta_to_research_case(company, review)

            case_error = st.session_state.pop(
                "_wfz_evidence_delta_case_writeback_error",
                None,
            )
            if isinstance(case_error, str) and case_error:
                st.error(f"写入研究案件失败：{case_error}")
            case_notice = st.session_state.pop(
                "_wfz_evidence_delta_case_writeback_notice",
                None,
            )
            if isinstance(case_notice, str) and case_notice:
                st.success(case_notice)

    review = st.session_state.get(result_key)
    if isinstance(review, dict):
        _show_evidence_delta_review(review)  # type: ignore[arg-type]
        if st.button(
            "返回研究案件查看本次更新",
            width="stretch",
            key=f"evidence_delta_return_to_case_{company['canonical_code']}",
        ):
            _switch_page("workspace")
        if st.button(
            "另存当前浏览器兼容基准",
            width="stretch",
            key=f"save_evidence_delta_{company['canonical_code']}",
        ):
            _queue_browser_research_command(
                "save_evidence_checkpoint",
                company,
            )
            st.session_state["_wfz_evidence_checkpoint_notice"] = (
                "已请求把本次核验时间另存到当前浏览器的兼容档案；"
                "研究案件自己的检查点已由案件流程独立维护。"
            )
            st.rerun()

    snapshot = _browser_research_snapshot()
    if snapshot["storage_status"] == "unavailable":
        st.warning(
            "当前浏览器禁止本机存储，基准只能在本次访问中短暂保留。"
        )
    else:
        st.caption(
            f"每台设备最多保存 {MAX_EVIDENCE_CHECKPOINTS} 家公司的核验基准；"
            "不保存姓名、联系方式、公告正文或年报文件，也不占用Render数据库。"
        )
    st.warning(
        "公告分类和关注程度用于安排阅读顺序，不预测股价，也不代表利好、"
        "利空或买卖建议。"
    )
    if st.button(
        "把新证据带入研究结论账本",
        width="stretch",
        key=f"evidence_delta_to_thesis_{company['canonical_code']}",
    ):
        _switch_page("thesis_ledger")
    show_product_footer()


def _research_theses_for(
    company: CompanyIdentity,
) -> list[Mapping[str, object]]:
    """Return this company's validated device-local research theses."""
    snapshot = _browser_research_snapshot()
    return [
        thesis
        for thesis in snapshot["research_theses"]
        if isinstance(thesis, Mapping)
        and thesis.get("canonical_code") == company["canonical_code"]
    ]


def _latest_evidence_items_for(
    company: CompanyIdentity,
) -> list[Mapping[str, object]]:
    """Reuse only the latest in-session Evidence Delta result."""
    result = st.session_state.get(
        f"_wfz_evidence_delta_result_{company['canonical_code']}"
    )
    if not isinstance(result, Mapping):
        return []
    result_company = result.get("company")
    if (
        not isinstance(result_company, Mapping)
        or result_company.get("canonical_code") != company["canonical_code"]
    ):
        return []
    items = result.get("items")
    if not isinstance(items, list):
        return []
    return [item for item in items if isinstance(item, Mapping)]


def _iso_date(value: object) -> str:
    """Return a small ISO date string for one validated evidence item."""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value).strip()[:10]


def render_research_thesis_page() -> None:
    """Maintain human-reviewed hypotheses against official evidence."""
    apply_product_theme()
    show_compact_page_header(
        "04 / 研究结论账本 · THESIS LEDGER",
        "研究结论账本",
        "把研究假设、支持条件、失效条件和官方新证据放在同一条可追溯"
        "记录中。系统只匹配主题，证据方向和结论状态必须由用户确认。",
    )
    company = _selected_company()
    if company is None:
        st.warning("请先选择要建立研究结论账本的上市公司。")
        company = _render_company_search(
            key_prefix="thesis_ledger",
            navigate_on_success=False,
        )
    if company is None:
        show_product_footer()
        return

    _show_company_banner(company)
    notice = st.session_state.pop("_wfz_thesis_ledger_notice", None)
    if isinstance(notice, str):
        st.success(notice)

    theses = _research_theses_for(company)
    counts = thesis_status_counts(theses)
    metric_columns = st.columns(4)
    for column, status in zip(metric_columns, THESIS_STATUSES):
        column.metric(status, counts[status])

    st.subheader("建立一条可证伪的研究假设")
    st.caption(
        "不要只写“公司很好”。同时写清楚什么公开证据会支持它，以及出现"
        "什么情况时应放弃或修改它。"
    )
    with st.form(
        f"create_thesis_{company['canonical_code']}",
        clear_on_submit=True,
    ):
        hypothesis = st.text_area(
            "研究假设",
            max_chars=240,
            placeholder=(
                "例如：公司收入增长能够转化为持续的经营现金流改善。"
            ),
        )
        topic = st.selectbox("对应研究主题", THESIS_TOPICS)
        confirmation = st.text_area(
            "支持条件",
            max_chars=360,
            placeholder=(
                "例如：连续两个报告期经营现金流增速不低于收入增速，"
                "且应收账款占收入比例未明显上升。"
            ),
        )
        invalidation = st.text_area(
            "失效条件",
            max_chars=360,
            placeholder=(
                "例如：利润增长但经营现金流持续下降，或应收账款增速"
                "长期显著高于收入增速。"
            ),
        )
        create_submitted = st.form_submit_button(
            "保存研究假设到当前浏览器",
            type="primary",
            width="stretch",
        )
    if create_submitted:
        if not all(
            value.strip()
            for value in (hypothesis, confirmation, invalidation)
        ):
            st.error("研究假设、支持条件和失效条件都需要填写。")
        else:
            _queue_browser_research_command(
                "save_research_thesis",
                company,
                thesis_id=f"{company['canonical_code']}:{time_ns()}",
                hypothesis=hypothesis,
                confirmation_criteria=confirmation,
                invalidation_criteria=invalidation,
                topic=topic,
            )
            st.session_state["_wfz_thesis_ledger_notice"] = (
                "已请求把研究假设保存到当前浏览器；页面刷新后生效。"
            )
            st.rerun()

    evidence_items = _latest_evidence_items_for(company)
    if evidence_items:
        st.info(
            f"已连接本次会话中最近一次证据增量结果，共 "
            f"{len(evidence_items)} 条官方公告。账本只按主题匹配，"
            "不会自动判断支持或反驳。"
        )
    else:
        st.info(
            "当前会话还没有这家公司的证据增量结果。可以先建立假设，"
            "再去证据增量 Agent 核验最新官方公告。"
        )
        if st.button(
            "先去核验官方新证据",
            width="stretch",
            key=f"thesis_to_evidence_delta_{company['canonical_code']}",
        ):
            _switch_page("evidence_delta")

    st.subheader(f"当前公司研究假设｜{len(theses)} 条")
    if not theses:
        st.caption("还没有保存研究假设。先完成上面的三项输入即可建立第一条。")

    for thesis in theses:
        thesis_id = str(thesis["thesis_id"])
        safe_key = thesis_id.replace(":", "_").replace(".", "_")
        matches = matching_evidence_items(thesis, evidence_items)
        with st.container(border=True):
            st.caption(
                f"{thesis['topic']}｜人工状态：{thesis['status']}｜"
                f"最后更新：{thesis['updated_at']}"
            )
            st.markdown(f"### {thesis['hypothesis']}")
            criteria_columns = st.columns(2)
            with criteria_columns[0]:
                st.markdown("**支持条件**")
                st.write(thesis["confirmation_criteria"])
            with criteria_columns[1]:
                st.markdown("**失效条件**")
                st.write(thesis["invalidation_criteria"])

            if thesis.get("review_note"):
                st.markdown(f"**最近人工复核：** {thesis['review_note']}")
            if thesis.get("evidence_url"):
                st.caption(
                    f"已引用官方证据：{thesis.get('evidence_date', '')}｜"
                    f"{thesis.get('evidence_title', '')}"
                )
                st.link_button(
                    "查看已引用的官方原文",
                    str(thesis["evidence_url"]),
                )

            if matches:
                st.markdown("**最近主题匹配证据｜方向待人工判断**")
                for item in matches:
                    st.caption(
                        f"{_iso_date(item.get('published_date'))}｜"
                        f"{item.get('title', '')}"
                    )

            evidence_labels = ["不引用官方证据"]
            evidence_by_label: dict[str, Mapping[str, object]] = {}
            for index, item in enumerate(matches, start=1):
                label = (
                    f"{index}｜{_iso_date(item.get('published_date'))}｜"
                    f"{str(item.get('title', ''))[:80]}"
                )
                evidence_labels.append(label)
                evidence_by_label[label] = item

            with st.form(f"review_thesis_{safe_key}"):
                current_status = str(thesis["status"])
                status = st.selectbox(
                    "人工复核状态",
                    THESIS_STATUSES,
                    index=THESIS_STATUSES.index(current_status),
                    key=f"thesis_status_{safe_key}",
                )
                review_note = st.text_area(
                    "复核备注",
                    value=str(thesis.get("review_note", "")),
                    max_chars=360,
                    placeholder=(
                        "说明为什么支持、为什么出现反方证据，或还缺少什么。"
                    ),
                    key=f"thesis_note_{safe_key}",
                )
                evidence_label = st.selectbox(
                    "引用本次主题匹配的官方证据（可选）",
                    evidence_labels,
                    key=f"thesis_evidence_{safe_key}",
                )
                review_submitted = st.form_submit_button(
                    "保存人工复核",
                    width="stretch",
                )
            if review_submitted:
                evidence = evidence_by_label.get(evidence_label)
                _queue_browser_research_command(
                    "update_research_thesis",
                    company,
                    thesis_id=thesis_id,
                    status=status,
                    review_note=review_note,
                    evidence_title=(
                        str(evidence.get("title", "")) if evidence else ""
                    ),
                    evidence_url=(
                        str(evidence.get("source_url", ""))
                        if evidence else ""
                    ),
                    evidence_date=(
                        _iso_date(evidence.get("published_date"))
                        if evidence else ""
                    ),
                )
                st.session_state["_wfz_thesis_ledger_notice"] = (
                    "已请求保存人工复核结果；页面刷新后生效。"
                )
                st.rerun()

            if st.button(
                "删除这条研究假设",
                key=f"delete_thesis_{safe_key}",
            ):
                _queue_browser_research_command(
                    "delete_research_thesis",
                    company,
                    thesis_id=thesis_id,
                )
                st.session_state["_wfz_thesis_ledger_notice"] = (
                    "已请求从当前浏览器删除这条研究假设。"
                )
                st.rerun()

    report_html = build_thesis_ledger_report_html(
        company,
        theses,
        generated_on=date.today(),
    )
    st.download_button(
        "下载研究结论账本（HTML）",
        data=report_html,
        file_name=(
            f"{company['code']}_{company['name']}_研究结论账本_"
            f"{date.today().isoformat()}.html"
        ),
        mime="text/html",
        width="stretch",
        disabled=not theses,
    )

    snapshot = _browser_research_snapshot()
    if snapshot["storage_status"] == "unavailable":
        st.warning("当前浏览器禁止本机存储，账本无法跨访问保留。")
    else:
        st.caption(
            f"每台设备最多保存 {MAX_RESEARCH_THESES} 条研究假设。记录持久化"
            "在当前浏览器；为显示和导出，内容会进入当前应用会话，但不会写入"
            "服务器数据库。清除本站浏览数据后记录会消失。"
        )
    st.warning(
        "请勿填写客户资料、持仓、未公开信息或其他敏感内容。主题匹配不代表"
        "支持、反驳、利好或利空；账本不构成投资建议。"
    )
    show_product_footer()


def _show_announcement_wall(announcements: pd.DataFrame) -> None:
    """Render a concise, source-linked official disclosure wall."""
    st.subheader("最新官方动态")
    st.caption(
        "系统按需同步公开公告并最多缓存1小时，不需要开发者每天更新；"
        "“关注程度”表示需要阅读的优先级，不代表利好或利空。"
    )
    if announcements.empty:
        st.info("查询范围内暂未取得可展示的官方公告。")
        return

    category_filter = st.multiselect(
        "筛选公告类别",
        options=sorted(announcements["category"].unique()),
        placeholder="默认显示全部类别",
    )
    display_frame = announcements
    if category_filter:
        display_frame = display_frame.loc[
            display_frame["category"].isin(category_filter)
        ]

    for item in display_frame.head(12).itertuples(index=False):
        with st.container(border=True):
            metadata_column, link_column = st.columns([5, 1])
            with metadata_column:
                st.markdown(f"**{item.title}**")
                st.caption(
                    f"{item.date.isoformat()}｜{item.category}｜"
                    f"关注程度：{item.attention}｜来源：巨潮资讯"
                )
            with link_column:
                st.markdown(
                    f"[查看原文 ↗]({item.url})",
                )


def render_company_research_page() -> None:
    """Render company overview, market metrics, and official dynamics."""
    apply_product_theme()
    show_compact_page_header(
        "01 / 公司证据工作台 · COMPANY EVIDENCE",
        "公司证据工作台",
        "一个页面查看上市公司身份、市场概览、官方动态和最新年报入口。",
    )
    company = _selected_company()
    if company is None:
        st.warning("请先选择研究对象。")
        _render_company_search(
            key_prefix="company",
            navigate_on_success=False,
        )
        show_product_footer()
        return

    _show_company_banner(company)
    started_at = perf_counter()
    with st.status(
        "正在同时读取公开行情与官方公告……",
        expanded=True,
    ) as run_status:
        market_frame, metrics, announcements = _load_company_research_data(
            company
        )
        _write_run_status(
            run_status,
            "行情指标已完成计算。"
            if metrics is not None
            else "行情数据链本次未完成，其他功能继续。"
        )
        _write_run_status(
            run_status,
            f"官方公告已完成核验，共 {len(announcements)} 条。"
            if announcements is not None
            else "官方公告数据链本次未完成，行情结果继续展示。"
        )
        elapsed_seconds = perf_counter() - started_at
        available_count = sum(
            (metrics is not None, announcements is not None)
        )
        _update_run_status(
            run_status,
            label=(
                f"公司研究数据同步完成｜{available_count}/2 条数据链可用｜"
                f"{elapsed_seconds:.1f} 秒"
            ),
            state="complete" if available_count else "error",
            expanded=False,
        )

    _show_research_run_summary(
        elapsed_seconds,
        {
            "公开行情": metrics is not None,
            "官方公告": announcements is not None,
        },
    )

    st.subheader("市场概览")
    if metrics is None:
        st.warning(
            "历史行情数据源暂时不可用。年报分析和手工上传功能仍可使用。"
        )
    else:
        columns = st.columns(4)
        columns[0].metric(
            "最新收盘价",
            f"¥{metrics['latest_close']:,.2f}",
            _format_percent(metrics["daily_change"]),
        )
        columns[1].metric(
            "近20交易日",
            _format_percent(metrics["return_20d"]),
        )
        columns[2].metric(
            "年化历史波动率",
            _format_percent(metrics["annualised_volatility"]),
        )
        columns[3].metric(
            "区间最大回撤",
            _format_percent(metrics["max_drawdown"]),
        )
        st.caption(
            f"行情最后日期：{metrics['latest_date']}；前复权日线；"
            f"来源：{market_frame.attrs.get('source', '公开行情适配器')}；"
            "所有指标由Python计算。历史表现不代表未来结果。"
        )

    action_columns = st.columns(5)
    if action_columns[0].button(
        "运行综合研究 Agent",
        width="stretch",
        type="primary",
    ):
        _switch_page("comprehensive")
    if action_columns[1].button(
        "查看完整K线与市场表现",
        width="stretch",
    ):
        _switch_page("market")
    if action_columns[2].button(
        "进入市场异动 Agent",
        width="stretch",
    ):
        _switch_page("anomaly")
    if action_columns[3].button(
        "进入 Historical Lens",
        width="stretch",
    ):
        _switch_page("historical")
    if action_columns[4].button(
        "进入年报与证据分析",
        width="stretch",
    ):
        _switch_page("annual")

    st.divider()
    if announcements is None:
        st.warning(
            "官方公告源暂时无法访问。系统不会使用未经核验的内容替代。"
        )
    else:
        latest_report = select_latest_annual_report(announcements)
        if latest_report is not None:
            with st.container(border=True):
                st.markdown("#### 最近完整年度报告")
                st.write(latest_report["title"])
                st.caption(
                    f"公告日期：{latest_report['date'].isoformat()}｜"
                    "来源：巨潮资讯"
                )
                st.link_button(
                    "查看官方年度报告",
                    str(latest_report["url"]),
                )
        _show_announcement_wall(announcements)
    show_product_footer()


def _build_kline_figure(frame: pd.DataFrame, company: CompanyIdentity) -> object:
    """Build a Chinese-market candlestick and volume figure."""
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots

    prepared = add_moving_averages(frame)
    figure = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.04,
        row_heights=[0.72, 0.28],
    )
    figure.add_trace(
        go.Candlestick(
            x=prepared["date"],
            open=prepared["open"],
            high=prepared["high"],
            low=prepared["low"],
            close=prepared["close"],
            name="日K",
            increasing_line_color="#d94841",
            decreasing_line_color="#159c74",
        ),
        row=1,
        col=1,
    )
    average_colours = {
        5: "#c28a24",
        20: "#3577a8",
        60: "#7c5aa6",
    }
    for window, colour in average_colours.items():
        figure.add_trace(
            go.Scatter(
                x=prepared["date"],
                y=prepared[f"ma_{window}"],
                mode="lines",
                line={"width": 1.4, "color": colour},
                name=f"MA{window}",
            ),
            row=1,
            col=1,
        )

    volume_colours = [
        "#d94841" if close >= open_price else "#159c74"
        for open_price, close in zip(
            prepared["open"],
            prepared["close"],
            strict=True,
        )
    ]
    figure.add_trace(
        go.Bar(
            x=prepared["date"],
            y=prepared["volume"],
            marker_color=volume_colours,
            name="成交量",
        ),
        row=2,
        col=1,
    )
    figure.update_layout(
        title=f"{company['name']}｜{company['canonical_code']}",
        height=680,
        margin={"l": 20, "r": 20, "t": 58, "b": 20},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(255,255,255,0.72)",
        hovermode="x unified",
        legend={"orientation": "h", "y": 1.04, "x": 0},
        xaxis_rangeslider_visible=False,
    )
    figure.update_yaxes(title_text="价格（元）", row=1, col=1)
    figure.update_yaxes(title_text="成交量", row=2, col=1)
    return figure


def render_market_page() -> None:
    """Render validated daily K-line data and deterministic risk metrics."""
    apply_product_theme()
    show_compact_page_header(
        "02 / K线与市场表现 · MARKET EVIDENCE",
        "K线与市场表现",
        "用日线、成交量和透明统计指标观察历史市场表现，不预测未来涨跌。",
    )
    company = _selected_company()
    if company is None:
        st.warning("请先在研究案件中选择一家中国上市公司。")
        _render_company_search(
            key_prefix="market",
            navigate_on_success=False,
        )
        show_product_footer()
        return

    _show_company_banner(company)
    control_columns = st.columns(2)
    period_label = control_columns[0].selectbox(
        "时间范围",
        options=["近1年", "近3年", "近5年"],
        index=1,
    )
    adjustment_label = control_columns[1].selectbox(
        "价格口径",
        options=["前复权", "不复权", "后复权"],
        index=0,
        help=(
            "前复权适合观察连续历史趋势；不复权显示当时真实成交价格；"
            "不同口径不能混合比较。"
        ),
    )
    period_days = {
        "近1年": 370,
        "近3年": 1_100,
        "近5年": 1_840,
    }
    adjustment = {
        "前复权": "qfq",
        "不复权": "",
        "后复权": "hfq",
    }
    end_date = date.today()
    start_date = end_date - timedelta(days=period_days[period_label])

    try:
        with st.spinner("正在读取并校验历史日线……"):
            market_frame = load_a_share_history(
                company["code"],
                start_date.isoformat(),
                end_date.isoformat(),
                adjustment[adjustment_label],
            )
            metrics = calculate_market_metrics(market_frame)
            activity = calculate_market_activity(market_frame, company)
    except (DataSourceError, ValueError) as error:
        st.error(str(error))
        st.info(
            "公开数据源恢复后可直接重试；该故障不会影响年报PDF分析。"
        )
        show_product_footer()
        return

    columns = st.columns(5)
    columns[0].metric("最新收盘", f"¥{metrics['latest_close']:,.2f}")
    columns[1].metric("20日收益率", _format_percent(metrics["return_20d"]))
    columns[2].metric("60日收益率", _format_percent(metrics["return_60d"]))
    columns[3].metric(
        "年化波动率",
        _format_percent(metrics["annualised_volatility"]),
    )
    columns[4].metric(
        "最大回撤",
        _format_percent(metrics["max_drawdown"]),
    )

    _show_market_activity_evidence(activity)
    research_columns = st.columns(2)
    if research_columns[0].button(
        "进入成交量与换手率研究",
        type="primary",
        width="stretch",
        key=f"market_to_volume_turnover_{company['canonical_code']}",
    ):
        _switch_page("volume_turnover")
    if research_columns[1].button(
        "进入市场异动 Agent 查看候选日期",
        width="stretch",
        key=f"market_to_anomaly_{company['canonical_code']}",
    ):
        _switch_page("anomaly")

    figure = _build_kline_figure(market_frame, company)
    st.plotly_chart(
        figure,
        width="stretch",
        config={"displaylogo": False},
    )
    st.caption(
        f"数据截至 {metrics['latest_date']}；{adjustment_label}日线；"
        f"有效观测 {metrics['observations']} 个交易日。"
        f"来源：{market_frame.attrs.get('source', '公开行情适配器')}。"
        "红色表示收盘不低于开盘，绿色表示收盘低于开盘。"
    )
    st.warning(
        "K线和历史统计只描述已经发生的市场表现，不能单独证明公司价值，"
        "也不构成买入、卖出或持有建议。"
    )
    show_product_footer()


def _build_volume_turnover_figure(
    history: pd.DataFrame,
    company: CompanyIdentity,
) -> object:
    """Plot bounded participation ratios without exposing ambiguous units."""
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots

    figure = make_subplots(specs=[[{"secondary_y": True}]])
    figure.add_trace(
        go.Bar(
            x=history["date"],
            y=history["volume_ratio_20d"],
            name="成交量 / 前20日中位数",
            marker_color="#3577a8",
            opacity=0.72,
            hovertemplate="%{x}<br>成交量倍数 %{y:.2f}x<extra></extra>",
        ),
        secondary_y=False,
    )
    figure.add_trace(
        go.Scatter(
            x=history["date"],
            y=history["ordinary_turnover"],
            mode="lines+markers",
            name="普通换手率",
            line={"color": "#c28a24", "width": 2},
            marker={"size": 4},
            hovertemplate="%{x}<br>普通换手率 %{y:.2%}<extra></extra>",
        ),
        secondary_y=True,
    )
    figure.add_hline(
        y=1,
        line_dash="dot",
        line_color="rgba(53, 119, 168, 0.55)",
        annotation_text="前20日中位数",
        secondary_y=False,
    )
    figure.update_layout(
        title=(
            f"{company['name']}｜最近 {len(history)} 个交易日量能结构"
        ),
        height=520,
        margin={"l": 20, "r": 20, "t": 58, "b": 20},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(255,255,255,0.72)",
        hovermode="x unified",
        legend={"orientation": "h", "y": 1.08, "x": 0},
    )
    figure.update_yaxes(
        title_text="成交量倍数",
        rangemode="tozero",
        secondary_y=False,
    )
    figure.update_yaxes(
        title_text="普通换手率",
        tickformat=".1%",
        rangemode="tozero",
        secondary_y=True,
    )
    return figure


def _show_effective_turnover_verification(
    snapshot: VolumeTurnoverSnapshot,
) -> None:
    """Offer a manual, provenance-aware effective-turnover calculation."""
    with st.expander("有效换手率验证模式（可选）"):
        st.write(
            "免费公开日线只能稳定取得普通换手率。若你有同一日期、"
            "同一单位的无限售流通股本和自由流通股本，可以在这里验证"
            "有效换手率；系统不会自动猜测缺失股本。"
        )
        with st.form("effective_turnover_verification"):
            share_columns = st.columns(2)
            circulating_shares = share_columns[0].number_input(
                "无限售流通股本",
                min_value=0.0,
                value=0.0,
                step=1_000.0,
                help="可使用万股、亿股或股，但两个输入必须采用同一单位。",
            )
            free_float_shares = share_columns[1].number_input(
                "自由流通股本",
                min_value=0.0,
                value=0.0,
                step=1_000.0,
                help="应排除大股东、战略持股等实际上不易交易的股份。",
            )
            evidence_columns = st.columns(2)
            evidence_date = evidence_columns[0].date_input(
                "股本数据日期",
                value=date.fromisoformat(snapshot["latest_date"]),
                max_value=date.today(),
            )
            evidence_source = evidence_columns[1].text_input(
                "可追溯来源",
                placeholder="例如：公司公告第X页或已授权数据接口",
            )
            submitted = st.form_submit_button(
                "验证有效换手率",
                width="stretch",
            )

        if not submitted:
            st.caption(
                "计算公式：普通换手率 × 无限售流通股本 ÷ "
                "自由流通股本。两个股本输入只要求单位一致。"
            )
            return
        if snapshot["ordinary_turnover"] is None:
            st.error("当前缺少普通换手率，无法继续验证有效换手率。")
            return
        if not evidence_source.strip():
            st.error("请填写股本数据的可追溯来源。")
            return
        if evidence_date.isoformat() > snapshot["latest_date"]:
            st.error("股本数据日期不能晚于当前行情日期。")
            return

        try:
            result = calculate_effective_turnover(
                snapshot["ordinary_turnover"],
                circulating_shares,
                free_float_shares,
            )
        except ValueError as error:
            st.error(str(error))
            return

        result_columns = st.columns(3)
        result_columns[0].metric(
            "自由流通股本占比",
            _format_percent(result["free_float_ratio"]),
        )
        result_columns[1].metric(
            "换手率调整倍数",
            f"{result['adjustment_multiple']:.2f}倍",
        )
        result_columns[2].metric(
            "验证后的有效换手率",
            _format_percent(result["effective_turnover"]),
        )
        st.success(
            f"计算完成：{result['formula']}。"
        )
        st.caption(
            f"行情日期：{snapshot['latest_date']}；股本日期："
            f"{evidence_date.isoformat()}；来源：{evidence_source.strip()}。"
            "若两个日期不同，仍应检查期间是否发生增发、回购、解禁或"
            "其他股本变化。"
        )


def render_volume_turnover_page() -> None:
    """Render a dedicated, non-predictive participation research page."""
    apply_product_theme()
    show_compact_page_header(
        "03 / 成交量与换手率 · PARTICIPATION RESEARCH",
        "成交量与换手率研究",
        "分开核验成交量、普通换手率和可选有效换手率，"
        "观察交易活跃度而不预测未来涨跌。",
    )
    company = _selected_company()
    if company is None:
        st.warning("请先在研究案件中选择一家中国上市公司。")
        _render_company_search(
            key_prefix="volume_turnover",
            navigate_on_success=False,
        )
        show_product_footer()
        return

    _show_company_banner(company)
    end_date = date.today()
    start_date = end_date - timedelta(days=550)
    started_at = perf_counter()
    try:
        with st.status(
            "正在读取成交量与换手率历史……",
            expanded=True,
        ) as run_status:
            market_frame = load_a_share_history(
                company["code"],
                start_date.isoformat(),
                end_date.isoformat(),
                "qfq",
            )
            _write_run_status(
                run_status,
                f"已取得 {len(market_frame)} 个交易日，正在计算历史基准。"
            )
            snapshot = build_volume_turnover_snapshot(
                market_frame,
                company,
            )
            history = build_volume_turnover_history(market_frame)
            elapsed_seconds = perf_counter() - started_at
            _update_run_status(
                run_status,
                label=(
                    "成交量与换手率核验完成｜"
                    f"{elapsed_seconds:.1f} 秒"
                ),
                state="complete",
                expanded=False,
            )
    except (DataSourceError, ValueError) as error:
        _update_run_status(
            run_status,
            label="成交量与换手率数据链暂不可用",
            state="error",
            expanded=False,
        )
        st.error(str(error))
        st.info(
            "公开行情恢复后可直接重试；系统不会用估算值替代缺失数据。"
        )
        show_product_footer()
        return

    _show_research_run_summary(
        elapsed_seconds,
        {
            "公开行情": True,
            "普通换手率": snapshot["ordinary_turnover"] is not None,
        },
    )

    metric_columns = st.columns(4)
    metric_columns[0].metric(
        "最新成交量倍数",
        (
            "数据不足"
            if snapshot["volume_ratio_20d"] is None
            else f"{snapshot['volume_ratio_20d']:.2f}倍"
        ),
        snapshot["price_volume_pattern"],
        delta_color="off",
    )
    metric_columns[1].metric(
        "成交量历史分位",
        _format_percent(snapshot["volume_percentile_250d"]),
        (
            f"此前{snapshot['volume_percentile_sessions']}个有效交易日"
        ),
        delta_color="off",
    )
    metric_columns[2].metric(
        "普通换手率",
        _format_percent(snapshot["ordinary_turnover"]),
    )
    metric_columns[3].metric(
        "普通换手率历史分位",
        _format_percent(snapshot["turnover_percentile_250d"]),
        (
            f"此前{snapshot['turnover_percentile_sessions']}个有效交易日"
        ),
        delta_color="off",
    )
    st.caption(
        f"数据截至 {snapshot['latest_date']}；来源：{snapshot['source']}。"
        f"{snapshot['turnover_status']}。"
    )

    st.subheader("近20日活跃度结构")
    activity_columns = st.columns(3)
    activity_columns[0].metric(
        "明显放量日",
        f"{snapshot['high_volume_days']}日",
        "成交量≥前20日中位数2倍",
        delta_color="off",
    )
    activity_columns[1].metric(
        "普通换手率高位日",
        f"{snapshot['high_turnover_days']}日",
        "达到此前历史90%分位",
        delta_color="off",
    )
    activity_columns[2].metric(
        "两项同时出现",
        f"{snapshot['compound_activity_days']}日",
        "只描述重合，不代表强弱评分",
        delta_color="off",
    )

    with st.container(border=True):
        st.markdown("**规则化观察**")
        for observation in snapshot["observations"]:
            st.write(f"- {observation}")

    figure = _build_volume_turnover_figure(history, company)
    st.plotly_chart(
        figure,
        width="stretch",
        config={"displaylogo": False},
    )
    st.caption(
        "柱形表示当日成交量相对此前20日中位数的倍数；"
        "折线表示普通换手率。所有滚动基准都排除当日和未来数据。"
    )

    if snapshot["events"]:
        st.subheader("近20日异常活跃记录")
        event_rows = [
            {
                "日期": event["date"],
                "触发项目": event["event_type"],
                "日涨跌幅": _format_percent(event["daily_return"]),
                "成交量倍数": (
                    "数据不足"
                    if event["volume_ratio_20d"] is None
                    else f"{event['volume_ratio_20d']:.2f}倍"
                ),
                "普通换手率": _format_percent(event["turnover"]),
                "换手率历史分位": _format_percent(
                    event["turnover_percentile_250d"]
                ),
            }
            for event in snapshot["events"]
        ]
        st.dataframe(
            pd.DataFrame(event_rows),
            hide_index=True,
            width="stretch",
        )
    else:
        st.info(
            "近20个交易日未触发“明显放量”或“普通换手率历史高位”规则。"
        )

    _show_effective_turnover_verification(snapshot)
    st.warning(
        "成交量、普通换手率和有效换手率只描述交易参与程度。"
        "高活跃度可能对应上涨、下跌或事件冲击，不构成买入、"
        "卖出或持有建议。"
    )
    show_product_footer()


def render_limit_up_board_page() -> None:
    """Render one recent public limit-up pool as a research-first wall."""
    apply_product_theme()
    show_compact_page_header(
        "04 / 每日涨停板观察台 · LIMIT-UP BOARD",
        "每日涨停板观察台",
        "按交易日查看涨停家数、连板、成交额、普通换手率、"
        "封板时间和行业集中度，再选择需要深入研究的公司。",
    )
    st.info(
        "这是按需读取的公开涨停股池，不需要开发者每天手工更新。"
        "页面只描述已经发生的交易事实，不预测次日表现。"
    )

    with st.form("limit_up_board_form"):
        selected_date = st.date_input(
            "选择近期交易日",
            value=date.today(),
            max_value=date.today(),
            help=(
                "公开接口只提供近期数据；周末、休市日或数据尚未更新时，"
                "可选择前一个交易日。"
            ),
        )
        submitted = st.form_submit_button(
            "读取该日涨停板",
            type="primary",
            width="stretch",
        )

    if submitted:
        if not isinstance(selected_date, date):
            st.session_state.pop("limit_up_board_snapshot", None)
            st.error("请选择一个有效日期。")
        else:
            try:
                with st.spinner("正在读取并校验公开涨停股池……"):
                    pool_frame = load_limit_up_pool(
                        selected_date.isoformat()
                    )
                    snapshot = build_limit_up_board_snapshot(
                        pool_frame,
                        selected_date,
                    )
                st.session_state["limit_up_board_snapshot"] = snapshot
            except (DataSourceError, ValueError) as error:
                st.session_state.pop("limit_up_board_snapshot", None)
                st.error(str(error))

    stored_snapshot = st.session_state.get("limit_up_board_snapshot")
    snapshot: LimitUpBoardSnapshot | None = (
        stored_snapshot if isinstance(stored_snapshot, dict) else None
    )
    if snapshot is None:
        st.caption(
            "选择日期并点击读取后，这里会生成当日涨停板信息墙。"
        )
        show_product_footer()
        return

    rows = snapshot["rows"]
    if not rows:
        st.warning(
            f"{snapshot['trade_date']} 未取得涨停股池。"
            "该日可能休市、没有涨停公司，或公开源尚未更新；"
            "请尝试前一个交易日。"
        )
        show_product_footer()
        return

    summary_columns = st.columns(4)
    summary_columns[0].metric(
        "涨停家数",
        f"{snapshot['total_count']} 家",
    )
    summary_columns[1].metric(
        "连板家数",
        f"{snapshot['consecutive_board_count']} 家",
    )
    max_boards = snapshot["max_consecutive_boards"]
    summary_columns[2].metric(
        "最高连板",
        "数据不足" if max_boards is None else f"{max_boards} 板",
    )
    summary_columns[3].metric(
        "普通换手率中位数",
        _format_percent(snapshot["median_turnover"]),
    )
    st.caption(
        f"交易日：{snapshot['trade_date']}｜"
        f"首板 {snapshot['first_board_count']} 家｜"
        f"行业数量最多：{snapshot['leading_industry']}"
        f"（{snapshot['leading_industry_count']} 家）｜"
        f"来源：{snapshot['source']}。"
    )

    review = snapshot["review"]
    st.subheader("盘后市场结构复盘")
    st.caption(
        "以下内容由 Python 按固定规则汇总，只描述当日涨停池的"
        "梯队、行业、封板节奏和回封记录，不生成涨跌预测。"
    )
    review_metrics = st.columns(4)
    valid_first_times = review["valid_first_limit_time_count"]
    review_metrics[0].metric(
        "10点前首次封板",
        (
            "数据不足"
            if valid_first_times == 0
            else f"{review['early_seal_count']}/{valid_first_times} 家"
        ),
    )
    valid_break_counts = review["valid_break_count_count"]
    review_metrics[1].metric(
        "开板后回封",
        (
            "数据不足"
            if valid_break_counts == 0
            else f"{review['resealed_count']}/{valid_break_counts} 家"
        ),
    )
    review_metrics[2].metric(
        "头部行业占比",
        _format_percent(review["leading_industry_share"]),
    )
    review_metrics[3].metric(
        "涨停梯队层数",
        f"{len(review['ladder'])} 层",
    )

    structure_columns = st.columns([1, 2])
    with structure_columns[0]:
        st.markdown("#### 涨停梯队")
        ladder_rows = [
            {
                "梯队": f"{row['boards']}板",
                "公司数": row["company_count"],
                "占当日涨停": _format_percent(row["share"]),
            }
            for row in review["ladder"]
        ]
        st.dataframe(
            pd.DataFrame(ladder_rows),
            hide_index=True,
            width="stretch",
        )

    with structure_columns[1]:
        st.markdown("#### 行业结构（前五）")
        industry_rows = [
            {
                "行业": row["industry"],
                "涨停家数": row["company_count"],
                "连板家数": row["consecutive_count"],
                "合计成交额": _format_optional_cny_100m(
                    row["total_amount"]
                ),
                "普通换手率中位数": _format_percent(
                    row["median_turnover"]
                ),
            }
            for row in review["industries"][:5]
        ]
        st.dataframe(
            pd.DataFrame(industry_rows),
            hide_index=True,
            width="stretch",
        )

    with st.container(border=True):
        st.markdown("**规则化观察**")
        for observation in review["observations"]:
            st.write(f"- {observation}")

    st.subheader("头部涨停观察")
    st.caption(
        "默认依次按连板数、炸板次数、首次封板时间、封板资金和"
        "普通换手率排序；这是研究顺序，不是买入评分。"
    )
    for rank, row in enumerate(rows[:5], start=1):
        company = build_company_identity(row["code"], row["name"])
        with st.container(border=True):
            title_column, status_column = st.columns([3, 1])
            title_column.markdown(
                f"### {rank}. {row['name']}｜"
                f"{company['canonical_code']}"
            )
            boards = row["consecutive_boards"]
            status_column.markdown(
                "**连板数据不足**"
                if boards is None
                else f"**{boards} 板**"
            )

            metric_columns = st.columns(4)
            metric_columns[0].metric(
                "涨跌幅",
                _format_percent(row["daily_change"]),
            )
            metric_columns[1].metric(
                "普通换手率",
                _format_percent(row["turnover"]),
            )
            metric_columns[2].metric(
                "成交额",
                _format_optional_cny_100m(row["amount"]),
            )
            metric_columns[3].metric(
                "首次封板",
                row["first_limit_time"] or "数据不足",
            )
            break_count = row["break_count"]
            st.caption(
                f"行业：{row['industry']}｜"
                f"炸板次数："
                f"{'数据不足' if break_count is None else break_count}｜"
                f"封板资金：{_format_optional_cny_100m(row['sealed_funds'])}｜"
                f"涨停统计：{row['limit_statistics'] or '数据不足'}。"
            )
            if st.button(
                "进入该公司专项研究",
                width="stretch",
                key=(
                    f"limit_up_to_company_{snapshot['trade_date']}_"
                    f"{row['code']}"
                ),
            ):
                _store_selected_company(company)
                _switch_page("company")

    st.subheader("完整观察表")
    table_rows = []
    for rank, row in enumerate(rows[:30], start=1):
        table_rows.append(
            {
                "排名": rank,
                "代码": row["code"],
                "名称": row["name"],
                "连板数": row["consecutive_boards"],
                "普通换手率": _format_percent(row["turnover"]),
                "成交额": _format_optional_cny_100m(row["amount"]),
                "封板资金": _format_optional_cny_100m(
                    row["sealed_funds"]
                ),
                "首次封板": row["first_limit_time"] or "数据不足",
                "炸板次数": row["break_count"],
                "所属行业": row["industry"],
            }
        )
    st.dataframe(
        pd.DataFrame(table_rows),
        hide_index=True,
        width="stretch",
    )
    if snapshot["total_count"] > len(table_rows):
        st.caption(
            f"为保持页面清晰，表格展示排序后的前 {len(table_rows)} 家；"
            f"当日涨停股池共 {snapshot['total_count']} 家。"
        )

    action_columns = st.columns(2)
    action_columns[0].link_button(
        "查看东方财富涨停板原始页面",
        "https://quote.eastmoney.com/ztb/detail#type=ztgc",
        width="stretch",
    )
    if action_columns[1].button(
        "用股票代码进入自选股雷达",
        width="stretch",
        key=f"limit_up_to_radar_{snapshot['trade_date']}",
    ):
        _switch_page("radar")

    with st.expander("为什么这里仍标注普通换手率"):
        st.write(
            "公开涨停股池提供的是成交量相对于普通流通股本的换手率。"
            "真正的有效换手率还需要可核验的时点自由流通股本，"
            "目前可靠接口需要额外数据权限，因此本产品不会自行估算或"
            "把普通换手率改名为有效换手率。"
        )
    st.warning(
        "涨停、连板、高成交额或高换手都不等于公司基本面改善，"
        "也不构成买入、卖出或持有建议。首次与最后封板时间、"
        "炸板次数和封板资金均为公开源的当日快照。"
    )
    show_product_footer()


def _scan_market_radar_company(
    company: CompanyIdentity,
    start_date: date,
    end_date: date,
) -> ResearchQueueRow:
    """Build one isolated company result for the bounded radar worker pool."""
    market_frame = load_a_share_history(
        company["code"],
        start_date.isoformat(),
        end_date.isoformat(),
        "qfq",
    )
    activity = calculate_market_activity(market_frame, company)
    radar_row = build_market_radar_row(
        company,
        activity,
        market_source=str(
            market_frame.attrs.get(
                "source",
                "公开行情适配器",
            )
        ),
        turnover_source=str(
            market_frame.attrs.get(
                "turnover_source",
                "公开行情字段或暂未取得",
            )
        ),
    )
    disclosure_start = end_date - timedelta(days=45)
    try:
        announcements = load_company_announcements(
            company["code"],
            disclosure_start.isoformat(),
            end_date.isoformat(),
        )
    except (DataSourceError, ValueError):
        disclosure_records = None
        disclosure_status = "官方公告源暂不可用"
    else:
        disclosure_records = announcements.to_dict("records")
        disclosure_status = (
            f"已核验近45日公告 {len(disclosure_records)} 条"
        )
    return build_research_queue_row(
        radar_row,
        disclosure_records,
        as_of_date=end_date,
        disclosure_status=disclosure_status,
    )


def _scan_market_radar(
    codes: list[str],
) -> tuple[list[ResearchQueueRow], list[str]]:
    """Scan up to three companies concurrently and isolate every failure."""
    offline_matches = {
        code: matches[0]
        for code in codes
        if (matches := resolve_company(code, None))
        and matches[0]["name"] != "待核验公司"
    }
    unresolved_codes = [code for code in codes if code not in offline_matches]
    directory: pd.DataFrame | None = None
    if unresolved_codes:
        try:
            directory = load_a_share_directory()
        except (DataSourceError, ValueError):
            directory = None

    end_date = date.today()
    start_date = end_date - timedelta(days=430)
    companies: list[CompanyIdentity] = []
    failures: list[str] = []
    for code in codes:
        matches = (
            [offline_matches[code]]
            if code in offline_matches
            else resolve_company(code, directory)
        )
        if not matches:
            failures.append(f"{code}：无法识别为当前支持的A股代码。")
            continue
        companies.append(matches[0])

    if not companies:
        return [], failures

    # Three workers shorten a five-company scan without creating an
    # unbounded burst against the free server or the public data providers.
    with ThreadPoolExecutor(
        max_workers=min(3, len(companies)),
        thread_name_prefix="wfz-radar",
    ) as executor:
        company_futures = [
            (
                company,
                executor.submit(
                    _scan_market_radar_company,
                    company,
                    start_date,
                    end_date,
                ),
            )
            for company in companies
        ]

        rows: list[ResearchQueueRow] = []
        for company, future in company_futures:
            try:
                rows.append(future.result())
            except (DataSourceError, ValueError) as error:
                failures.append(f"{company['canonical_code']}：{error}")

    return rank_research_queue(rows), failures


def render_market_radar_page() -> None:
    """Render an on-demand, bounded watchlist research task queue."""
    apply_product_theme()
    show_compact_page_header(
        "05 / 自选股研究任务队列 · RESEARCH QUEUE",
        "自选股研究任务队列",
        "一次比较最多5家A股的涨停候选、成交量放大和普通换手率"
        "历史位置，再连接最近官方公告，生成可追溯的研究先后顺序。",
    )
    st.info(
        "这是按需扫描，不会提前下载或永久保存全市场资料。"
        "P1/P2/P3只安排研究任务先后，不代表上涨概率或投资价值。"
    )

    browser_snapshot = _browser_research_snapshot()
    local_watchlist = browser_snapshot.get("watchlist", [])
    local_watchlist_codes = [
        item["code"]
        for item in local_watchlist
        if isinstance(item, Mapping)
        and isinstance(item.get("code"), str)
    ][:MAX_LOCAL_WATCHLIST]
    default_watchlist_text = (
        ", ".join(local_watchlist_codes)
        if local_watchlist_codes
        else "600519, 300750, 000001"
    )
    if local_watchlist_codes:
        st.caption(
            f"已从当前浏览器读取 {len(local_watchlist_codes)} 家本机自选股；"
            "可一键扫描，也可在下方临时修改代码。"
        )

    with st.form("market_radar_form"):
        watchlist_text = st.text_area(
            "输入最多5个六位股票代码",
            value=default_watchlist_text,
            height=90,
            placeholder="例如：600519, 300750, 000001",
            help="可使用逗号、空格、分号或顿号分隔。",
        )
        local_submitted = False
        if local_watchlist_codes:
            local_submitted = st.form_submit_button(
                f"一键扫描我的本机自选股（{len(local_watchlist_codes)}家）",
                type="primary",
                width="stretch",
            )
        manual_submitted = st.form_submit_button(
            "开始扫描自选股",
            type="secondary" if local_watchlist_codes else "primary",
            width="stretch",
        )

    submitted = local_submitted or manual_submitted
    if submitted:
        scan_text = (
            ", ".join(local_watchlist_codes)
            if local_submitted
            else watchlist_text
        )
        parsed = parse_watchlist_codes(scan_text)
        if parsed["invalid_tokens"]:
            st.warning(
                "以下内容不是六位股票代码，已跳过："
                + "、".join(parsed["invalid_tokens"])
            )
        if parsed["duplicate_count"]:
            st.caption(
                f"已自动去除 {parsed['duplicate_count']} 个重复代码。"
            )
        if parsed["omitted_count"]:
            st.warning(
                f"为保护免费服务器，本次只扫描前5家公司；"
                f"另有 {parsed['omitted_count']} 家未进入本次扫描。"
            )

        if parsed["codes"]:
            scan_started = perf_counter()
            with st.spinner(
                f"正在核验 {len(parsed['codes'])} 家公司的公开行情……"
            ):
                rows, failures = _scan_market_radar(parsed["codes"])
            st.session_state["market_radar_rows"] = rows
            st.session_state["market_radar_failures"] = failures
            st.session_state["market_radar_elapsed_seconds"] = (
                perf_counter() - scan_started
            )
        else:
            st.session_state["market_radar_rows"] = []
            st.session_state["market_radar_failures"] = []
            st.session_state.pop("market_radar_elapsed_seconds", None)
            st.error("请至少输入一个有效的六位股票代码。")

    rows = st.session_state.get("market_radar_rows", [])
    failures = st.session_state.get("market_radar_failures", [])
    if not isinstance(rows, list):
        rows = []
    if not isinstance(failures, list):
        failures = []
    elapsed_seconds = st.session_state.get(
        "market_radar_elapsed_seconds"
    )
    if isinstance(elapsed_seconds, (int, float)):
        st.caption(
            f"本次扫描用时 {elapsed_seconds:.1f} 秒；"
            "为兼顾速度与公开数据源稳定性，同时核验最多3家公司。"
        )

    if failures:
        with st.expander("查看未完成扫描的公司", expanded=False):
            for failure in failures:
                st.write(f"- {failure}")

    if not rows:
        st.caption(
            "输入代码并点击扫描后，这里会生成当日自选股研究任务队列。"
        )
        show_product_footer()
        return

    p1_count = sum(
        row["research_priority"] == "P1｜立即核查" for row in rows
    )
    triggered_company_count = sum(
        row["trigger_count"] > 0 for row in rows
    )
    latest_dates = sorted({row["latest_date"] for row in rows})
    disclosure_verified_count = sum(
        row["disclosure_status"].startswith("已核验") for row in rows
    )
    summary_columns = st.columns(4)
    summary_columns[0].metric("成功扫描", f"{len(rows)} 家")
    summary_columns[1].metric(
        "P1研究任务",
        f"{p1_count} 家",
    )
    summary_columns[2].metric(
        "行情至少触发一项",
        f"{triggered_company_count} 家",
    )
    summary_columns[3].metric(
        "公告完成核验",
        f"{disclosure_verified_count} 家",
    )
    st.caption(
        "行情日期："
        + "、".join(latest_dates)
        + "。P1优先处理复合行情异动或两天内高关注官方公告；"
        "P2处理单项异动或七天内高/中关注公告；其余为P3。"
        "公告关注度来自标题主题，不表示利好或利空。"
    )
    queue_report_date = date.today()
    queue_report_html = build_research_queue_report_html(
        rows,
        scan_date=queue_report_date,
        failures=failures,
    )
    st.markdown("#### 保存本次任务队列")
    st.caption(
        "下载文件可离线打开，保留每家公司的优先级、"
        "任务原因、数据来源和官方公告链接。"
    )
    st.download_button(
        "下载自选股研究任务简报（HTML）",
        data=queue_report_html.encode("utf-8"),
        file_name=(
            f"WFZ_{queue_report_date.isoformat()}_自选股研究任务简报.html"
        ),
        mime="text/html",
        width="stretch",
        key="market_radar_queue_report",
    )

    for rank, row in enumerate(rows, start=1):
        company = row["company"]
        with st.container(border=True):
            title_column, status_column = st.columns([3, 1])
            title_column.markdown(
                f"### {rank}. {company['name']}｜"
                f"{company['canonical_code']}"
            )
            status_column.markdown(f"**{row['research_priority']}**")
            status_column.caption(row["radar_status"])

            metric_columns = st.columns(4)
            metric_columns[0].metric(
                "最新日涨跌幅",
                _format_percent(row["daily_return"]),
            )
            volume_ratio = row["volume_ratio_20d"]
            metric_columns[1].metric(
                "成交量 / 前20日",
                (
                    "数据不足"
                    if volume_ratio is None
                    else f"{volume_ratio:.2f}倍"
                ),
            )
            metric_columns[2].metric(
                "普通换手率",
                _format_percent(row["turnover"]),
            )
            metric_columns[3].metric(
                "换手率历史分位",
                _format_percent(row["turnover_percentile_250d"]),
            )

            signal_text = (
                "、".join(row["triggered_signals"])
                if row["triggered_signals"]
                else "未触发三项门槛"
            )
            st.write(
                f"**触发证据：{signal_text}**｜"
                f"可用证据 {row['available_signal_count']}/3 项。"
            )
            st.markdown(
                "**研究任务原因：** "
                + "；".join(row["research_reasons"])
                + "。"
            )
            st.caption(
                f"行情来源：{row['market_source']}｜"
                f"换手率来源：{row['turnover_source']}。"
                "普通换手率不等同于有效换手率。"
            )
            latest_disclosure = row["latest_disclosure"]
            if latest_disclosure is None:
                st.caption(
                    f"官方公告：{row['disclosure_status']}。"
                    "系统不会用媒体摘要或AI猜测填补。"
                )
            else:
                st.markdown("##### 最近官方公告")
                disclosure_text, disclosure_link = st.columns([5, 1])
                with disclosure_text:
                    st.write(f"**{latest_disclosure['title']}**")
                    st.caption(
                        f"{latest_disclosure['published_date']}｜"
                        f"{latest_disclosure['category']}｜"
                        f"关注程度：{latest_disclosure['attention']}｜"
                        f"距扫描日 {latest_disclosure['days_old']} 天｜"
                        "来源：官方披露"
                    )
                with disclosure_link:
                    st.link_button(
                        "查看原文 ↗",
                        latest_disclosure["source_url"],
                        width="stretch",
                    )

            action_columns = st.columns([2, 1, 1])
            if action_columns[0].button(
                "生成完整研究简报",
                type="primary",
                width="stretch",
                key=f"radar_to_comprehensive_{company['canonical_code']}",
            ):
                _handoff_market_radar_to_comprehensive(row)
            if action_columns[1].button(
                "异动复盘",
                width="stretch",
                key=f"radar_to_anomaly_{company['canonical_code']}",
            ):
                _store_selected_company(company)
                _switch_page("anomaly")
            if action_columns[2].button(
                "公司资料",
                width="stretch",
                key=f"radar_to_company_{company['canonical_code']}",
            ):
                _store_selected_company(company)
                _switch_page("company")

    st.warning(
        "任务队列只整理已经发生的公开行情和官方公告。涨停候选仍需"
        "核验交易所例外规则，公告与异动时间接近也不能证明因果关系；"
        "P1/P2/P3均不等于利好、利空或买卖信号。"
    )
    show_product_footer()


def render_market_anomaly_page() -> None:
    """Render a deterministic anomaly-to-official-evidence workflow."""
    apply_product_theme()
    show_compact_page_header(
        "06 / 市场异动研究 · MARKET ANOMALY AGENT",
        "市场异动研究 Agent",
        "自动核验涨停候选、成交量和普通换手率的历史位置，"
        "再把候选日期连接到当时已经公开的官方公告。",
    )
    company = _selected_company()
    if company is None:
        st.warning("请先在研究案件中选择一家中国上市公司。")
        _render_company_search(
            key_prefix="anomaly",
            navigate_on_success=False,
        )
        show_product_footer()
        return

    _show_company_banner(company)
    st.markdown(
        "**行情核验 → Python规则筛选 → 异动分型 → "
        "公告时间隔离 → Historical Lens复盘**"
    )
    st.caption(
        "筛选和关键数字全部由确定性Python完成；"
        "Agent负责组织步骤和证据，不负责预测价格。"
    )

    end_date = date.today()
    start_date = end_date - timedelta(days=550)
    started_at = perf_counter()
    try:
        with st.status(
            "正在同时读取行情与官方公告……",
            expanded=True,
        ) as run_status:
            (
                market_frame,
                announcements,
                market_error,
                announcement_error,
            ) = load_company_research_sources(
                company["code"],
                start_date.isoformat(),
                end_date.isoformat(),
                "qfq",
            )
            if market_frame is None:
                raise DataSourceError(
                    market_error or "公开行情源本次未返回有效数据。"
                )
            _write_run_status(
                run_status,
                f"已取得 {len(market_frame)} 个交易日，正在执行异动规则。"
            )
            activity = calculate_market_activity(market_frame, company)
            history_events = scan_market_activity_events(
                market_frame,
                company,
                max_results=60,
            )
            events = history_events[:8]
            report = build_market_anomaly_report(activity, events)
            if announcements is not None:
                _write_run_status(
                    run_status,
                    f"官方公告已完成核验，共 {len(announcements)} 条。"
                )
            else:
                _write_run_status(
                    run_status,
                    "官方公告源本次未完成；行情异动结果仍可独立查看。"
                )
            elapsed_seconds = perf_counter() - started_at
            _update_run_status(
                run_status,
                label=(
                    f"市场异动扫描完成｜发现 {len(events)} 个候选｜"
                    f"{elapsed_seconds:.1f} 秒"
                ),
                state="complete",
                expanded=False,
            )
    except (DataSourceError, ValueError) as error:
        _update_run_status(
            run_status,
            label="市场异动行情数据链暂不可用",
            state="error",
            expanded=False,
        )
        st.error(str(error))
        st.info(
            "公开行情源恢复后可直接重试；"
            "系统不会用过期样例或AI猜测替代真实行情。"
        )
        show_product_footer()
        return

    _show_research_run_summary(
        elapsed_seconds,
        {
            "公开行情": True,
            "普通换手率": activity["turnover"] is not None,
            "官方公告": announcements is not None and not announcement_error,
        },
    )

    _show_market_anomaly_report(report)
    st.divider()
    _show_market_activity_evidence(activity)
    st.divider()
    _show_anomaly_event_research(
        events,
        company,
        announcements,
        history_events=history_events,
        market_source=str(
            market_frame.attrs.get("source", "公开行情适配器")
        ),
        turnover_source=str(
            market_frame.attrs.get(
                "turnover_source",
                "公开行情字段或暂未取得",
            )
        ),
    )

    st.caption(
        f"行情来源：{market_frame.attrs.get('source', '公开行情适配器')}｜"
        "前复权日线仅用于连续趋势与异动筛选；"
        "完整历史复盘会切换为不复权口径并重新计算。"
    )
    show_product_footer()


def _announcement_evidence_records(
    announcements: pd.DataFrame,
) -> list[EvidenceRecord]:
    """Convert validated announcements to the shared evidence time schema."""
    records: list[EvidenceRecord] = []
    for item in announcements.itertuples(index=False):
        source_url = str(item.url)
        records.append(
            {
                "source_id": source_url,
                "source_type": str(item.category),
                "title": str(item.title),
                "published_date": item.date,
                "period_end": None,
                "source_url": source_url,
                "page_number": None,
                "evidence_grade": "A",
                "verification_status": "verified",
            }
        )
    return records


def _show_event_evidence_chain(
    chain: EventEvidenceChain,
    *,
    event_context: str | None = None,
) -> None:
    """Show official disclosures near a selected date without causal claims."""
    chain_title = (
        "异动—公告证据链"
        if event_context
        else "所选日期—公告证据链"
    )
    st.markdown(f"#### {chain_title}")
    context_text = f"｜异动类型：{event_context}" if event_context else ""
    st.caption(
        f"研究日期：{chain['event_date']}{context_text}｜"
        f"只检查含当日在内的最近 {chain['window_days']} 个自然日，"
        "且只允许使用当时已经公开的官方信息。"
    )

    if chain["status"] == "none":
        st.info(chain["conclusion"])
    else:
        st.success(chain["conclusion"])
        for item in chain["matches"]:
            with st.container(border=True):
                text_column, link_column = st.columns([5, 1])
                with text_column:
                    st.markdown(f"**{item['title']}**")
                    st.caption(
                        f"{item['relation']}｜{item['published_date']}｜"
                        f"{item['source_type']}｜证据等级 "
                        f"{item['evidence_grade']}"
                    )
                with link_column:
                    st.link_button(
                        "查看原文 ↗",
                        item["source_url"],
                        width="stretch",
                    )
        if chain["matched_count"] > len(chain["matches"]):
            st.caption(
                f"当前窗口共匹配 {chain['matched_count']} 条，"
                f"按时间接近程度展示前 {len(chain['matches'])} 条。"
            )

    st.warning(chain["limitation"])
    st.caption(
        f"时间隔离审计：另有 {chain['future_excluded_count']} 条"
        "截止日后公告未进入本证据链。"
    )


def _format_cny_100m(value: float) -> str:
    """Display audited RMB amounts in a compact Chinese reporting unit."""
    return f"¥{value / 100_000_000:,.2f}亿"


def _company_identity_from_financial_case(
    case: FinancialHistoryCase,
) -> CompanyIdentity:
    """Build the shared company identity directly from an audited case."""
    return {
        "code": case["company_code"],
        "name": case["company_name"],
        "exchange": case["exchange"],
        "exchange_name": case["exchange_name"],
        "canonical_code": case["canonical_code"],
    }


def _show_verified_financial_history(
    company: CompanyIdentity,
    selected_date: date,
) -> None:
    """Show publication-date-filtered audited history where available."""
    st.divider()
    st.subheader("当时已公开的多年财务趋势")
    st.caption(
        "每个年度只采用历史截止日前已经发布的官方年报版本；"
        "若后来发生追溯调整，系统从调整公告日开始切换版本。"
    )

    try:
        verified_cases = load_financial_history_catalog()
    except ValueError as error:
        st.warning(str(error))
        return
    verified_codes = {case["company_code"] for case in verified_cases}
    if company["code"] not in verified_codes:
        covered_names = "、".join(
            case["company_name"] for case in verified_cases
        )
        st.info(
            f"多年财务页码基准目前覆盖{covered_names}。"
            "其他A股公司仍可使用行情、公告和年报原文分析。"
        )
        return

    try:
        result = select_financial_history_as_of(
            load_verified_financial_history(company["code"]),
            selected_date,
        )
    except ValueError as error:
        st.warning(str(error))
        return

    points = result["points"]
    if not points:
        st.info(
            "截至所选日期，旗舰基准中尚无已经公开的完整年度财务数据。"
        )
        return

    latest = points[-1]
    metric_columns = st.columns(4)
    metric_columns[0].metric(
        f"{latest['period_year']}年营业收入",
        _format_cny_100m(latest["revenue"]),
        _format_percent(latest["revenue_growth"]),
    )
    metric_columns[1].metric(
        "归母净利润",
        _format_cny_100m(latest["net_profit"]),
        _format_percent(latest["net_profit_growth"]),
    )
    metric_columns[2].metric(
        "经营现金流净额",
        _format_cny_100m(latest["operating_cash_flow"]),
        _format_percent(latest["operating_cash_flow_growth"]),
    )
    metric_columns[3].metric(
        "负债占总资产",
        _format_percent(latest["liabilities_to_assets"]),
        _format_percentage_point_change(
            latest["liabilities_to_assets_change"]
        ),
        delta_color="off",
        help="总负债 ÷ 总资产，由Python确定性计算。",
    )

    with st.expander("查看盈利质量与现金质量", expanded=True):
        quality_columns = st.columns(4)
        quality_columns[0].metric(
            "归母净利率",
            _format_percent(latest["net_margin"]),
            _format_percentage_point_change(latest["net_margin_change"]),
            delta_color="off",
            help="归母净利润 ÷ 营业收入，由Python确定性计算。",
        )
        quality_columns[1].metric(
            "经营现金 / 归母净利润",
            f"{latest['cash_conversion']:.2f}倍",
            _format_multiple_change(latest["cash_conversion_change"]),
            delta_color="off",
            help=(
                "经营活动现金流量净额 ÷ 归母净利润。"
                "它用于观察利润与经营现金的匹配程度，"
                "不能单独判断企业质量。"
            ),
        )
        quality_columns[2].metric(
            "总资产",
            _format_cny_100m(latest["total_assets"]),
        )
        quality_columns[3].metric(
            "总负债",
            _format_cny_100m(latest["total_liabilities"]),
        )
        st.caption(
            "净利率、现金利润比和负债占总资产均由已核验年报数据计算。"
            "现金利润比高于或低于1倍都需要结合营运资本、税费、"
            "季节性和一次性项目继续解释，页面不自动给出利好或利空判断。"
        )

    if len(points) >= 2:
        try:
            import plotly.graph_objects as go
        except ModuleNotFoundError:
            st.caption(
                "当前环境未加载交互式图表组件；"
                "下方核验数据和年报证据仍可正常使用。"
            )
        else:
            years = [str(point["period_year"]) for point in points]
            figure = go.Figure()
            series = (
                ("营业收入", "revenue"),
                ("归母净利润", "net_profit"),
                ("经营现金流净额", "operating_cash_flow"),
            )
            for label, field_name in series:
                values = [
                    point[field_name] / 100_000_000
                    for point in points
                ]
                figure.add_trace(
                    go.Scatter(
                        x=years,
                        y=values,
                        mode="lines+markers",
                        name=label,
                        hovertemplate=(
                            f"{label}：%{{y:,.2f}}亿元"
                            "<extra></extra>"
                        ),
                    )
                )
            figure.update_layout(
                height=390,
                margin={"l": 15, "r": 15, "t": 20, "b": 20},
                hovermode="x unified",
                xaxis_title="财务年度",
                yaxis_title="人民币亿元",
                legend={"orientation": "h", "y": 1.12},
            )
            st.plotly_chart(
                figure,
                width="stretch",
                config={"displaylogo": False},
            )
    else:
        st.info("当前截止日只有一个完整年度，尚不能形成跨年趋势。")

    latest_growths = (
        latest["revenue_growth"],
        latest["net_profit_growth"],
        latest["operating_cash_flow_growth"],
    )
    if all(value is not None for value in latest_growths):
        st.info(
            f"{latest['period_year']}年相较上一已核验年度："
            f"营业收入 {_format_percent(latest['revenue_growth'])}，"
            f"归母净利润 {_format_percent(latest['net_profit_growth'])}，"
            "经营现金流净额 "
            f"{_format_percent(latest['operating_cash_flow_growth'])}。"
            "这里只描述年报数字变化，不解释为股价信号。"
        )

    st.markdown("#### 年报页码与版本")
    for point in reversed(points):
        basis_text = {
            "original": "首次披露",
            "restated": "追溯调整后",
            "reported": "本期披露",
        }[point["accounting_basis"]]
        with st.container(border=True):
            text_column, link_column = st.columns([5, 1])
            with text_column:
                st.markdown(
                    f"**{point['period_year']}年度｜{basis_text}**"
                )
                st.caption(
                    f"{point['report_title']}｜公开日期 "
                    f"{point['published_date'].isoformat()}｜"
                    f"主要数据第 {point['summary_page']} 页｜"
                    f"合并负债第 {point['balance_sheet_page']} 页｜"
                    "证据等级 A"
                )
                if point["notes"]:
                    st.caption(point["notes"])
            with link_column:
                st.link_button(
                    "查看年报 ↗",
                    point["source_url"],
                    width="stretch",
                )

    st.caption(
        f"时间隔离审计：截止 {result['as_of_date']}，"
        f"纳入 {len(points)} 个财务年度；另有 "
        f"{result['future_vintage_count']} 个尚未公开的报告版本被排除。"
    )


def _write_historical_snapshot_to_research_case(
    company: CompanyIdentity,
    snapshot: Mapping[str, object],
    evidence_result: Mapping[str, object] | None,
) -> None:
    """Write one explicitly locked Historical Lens snapshot to its case."""
    if not _research_case_write_ready():
        st.session_state["_wfz_historical_case_writeback_error"] = (
            "本机案件档案尚未完成读取或上一项更新仍在保存；"
            "为防止覆盖进度，本次没有写入。"
        )
        return

    try:
        requested_raw = snapshot["requested_date"]
        requested = (
            requested_raw
            if isinstance(requested_raw, date)
            else date.fromisoformat(str(requested_raw))
        )
        original_store = _research_case_store_snapshot()
        working_store, case = _ensure_company_research_case(
            original_store,
            company,
        )
        emitted_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        patch = build_historical_lens_case_patch(
            case,
            snapshot,
            evidence_result,
            patch_id=(
                f"historical:{company['canonical_code']}:"
                f"{requested.isoformat()}:{uuid4().hex}"
            ),
            emitted_at=emitted_at,
        )
        already_applied = patch["patch_id"] in case["applied_patch_ids"]
        updated_store = _reduce_research_case_command(
            working_store,
            "apply_patch",
            patch=patch,
        )
        if updated_store != original_store:
            _stage_research_case_store(
                updated_store,
                base_store_revision=int(original_store["store_revision"]),
            )
    except (
        KeyError,
        TypeError,
        ValueError,
        ResearchCaseCapacityError,
        ResearchCaseConflictError,
        ResearchCaseValidationError,
    ) as error:
        st.session_state["_wfz_historical_case_writeback_error"] = str(error)
        return

    official_count = len(
        evidence_result.get("accepted", [])
        if isinstance(evidence_result, Mapping)
        else []
    )
    if already_applied:
        notice = (
            f"{requested.isoformat()} 的相同历史快照已经存在，"
            "本次没有重复增加摘要、审计记录或案件版本。"
        )
    else:
        notice = (
            f"已把 {requested.isoformat()} 的历史快照写回这家公司的同一份研究案件；"
            f"本轮上游保留 {official_count} 条截止日前证据。"
            "后来1、3、6个月表现没有写入案件。"
        )
    st.session_state["_wfz_historical_case_writeback_notice"] = notice


def render_historical_lens_page() -> None:
    """Render a point-in-time research view without look-ahead information."""
    apply_product_theme()
    _sync_research_case_store()
    show_compact_page_header(
        "07 / 历史回看 · HISTORICAL LENS",
        "Historical Lens｜回到当时再研究",
        "冻结历史信息截止线，先查看当时已经公开的证据，"
        "再单独揭示后来1、3、6个月的市场表现。",
    )
    today = _utc_today()
    deep_link = parse_historical_deep_link(
        st.query_params,
        today=today,
    )
    deep_link_prefill = None
    deep_link_context = None
    if deep_link is not None:
        deep_link_token = (
            f"{deep_link['code']}|{deep_link['event_date'].isoformat()}|"
            f"{deep_link['source'] or 'direct'}"
        )
        if (
            st.session_state.get("_historical_deep_link_token")
            != deep_link_token
        ):
            resolved_companies = resolve_company(deep_link["code"])
            if resolved_companies:
                _store_selected_company(resolved_companies[0])
                deep_link_prefill = deep_link["event_date"].isoformat()
                deep_link_context = (
                    "来自下载版异动研究报告"
                    if deep_link["source"] == "anomaly-report"
                    else "来自分享链接"
                )
            st.session_state["_historical_deep_link_token"] = deep_link_token

    company = _selected_company()
    if company is None:
        # The verified offline identity keeps the flagship demonstration usable
        # when the live company directory is temporarily unavailable.
        company = resolve_company("600519")[0]
        _store_selected_company(company)
        st.info("尚未选择公司，已载入首个演示对象：贵州茅台。")

    _show_company_banner(company)
    historical_mission_active = (
        st.session_state.get("historical_game_mission_id")
        == HISTORICAL_MISSION_ID
        and company["code"] == HISTORICAL_GAME_MISSION["company_code"]
    )
    if historical_mission_active:
        mission = HISTORICAL_GAME_MISSION
        with st.container(border=True):
            st.caption("《消失的现金》已连接 · OPEN INVESTIGATION")
            st.markdown(f"#### {mission['title']}")
            st.write(mission["question"])
            st.caption(
                "请比较相邻日期中“当时已经公开的官方证据”是否发生变化。"
                "目标是找到证据第一次可见的边界，而不是猜测股价涨跌。"
            )
    st.info(
        "时间隔离规则：只有发布日期不晚于所选日期的信息，"
        "才允许进入“当时已知”。后来行情在点击前不会显示。"
    )

    prefill_raw = deep_link_prefill
    prefill_context = deep_link_context
    if prefill_raw is None:
        prefill_raw = st.session_state.pop(
            "historical_prefill_date",
            None,
        )
        prefill_context = st.session_state.pop(
            "historical_prefill_context",
            None,
        )
    prefill_date = None
    if prefill_raw is not None:
        try:
            candidate_date = date.fromisoformat(str(prefill_raw))
        except ValueError:
            candidate_date = None
        if (
            candidate_date is not None
            and today - timedelta(days=365 * 5)
            <= candidate_date
            <= today
        ):
            prefill_date = candidate_date

    earliest_date = today - timedelta(days=365 * 5)
    default_date = prefill_date or today - timedelta(days=365)
    selected_event = None
    flagship_events = []
    if company["code"] == "600519":
        try:
            flagship_events = load_moutai_flagship_events()
        except ValueError:
            flagship_events = []
            st.warning("已核验的重要日期暂时无法读取，可继续自由选择日期。")

        if flagship_events and not historical_mission_active:
            event_options = {"自由选择日期": None}
            for event in flagship_events:
                label = (
                    f"{event['event_date'].isoformat()}｜"
                    f"{event['title']}"
                )
                event_options[label] = event
            event_select_key = (
                f"historical_flagship_event_{company['code']}"
            )
            if prefill_date is not None:
                st.session_state.pop(event_select_key, None)
            event_label = st.selectbox(
                "快速选择已核验的重要日期",
                options=list(event_options),
                index=(
                    0
                    if prefill_date is not None
                    else len(event_options) - 1
                ),
                key=event_select_key,
                help=(
                    "这些日期只提供官方事件入口和时间锚点，"
                    "不会预设事件对股价的影响。"
                ),
            )
            selected_event = event_options[event_label]
            if selected_event is not None:
                default_date = selected_event["event_date"]

    if prefill_date is not None:
        context_text = (
            f"（{prefill_context}）"
            if isinstance(prefill_context, str)
            else ""
        )
        st.success(
            f"已从异常交易日回看 Agent 带入 {prefill_date.isoformat()}"
            f"{context_text}；以下内容仍严格按该日的信息截止线过滤。"
        )

    date_key_suffix = (
        selected_event["event_id"]
        if selected_event is not None
        else "custom"
    )
    date_input_key = (
        f"historical_timeline_{company['code']}_{date_key_suffix}"
    )
    if prefill_date is not None:
        st.session_state.pop(date_input_key, None)
    timeline_min = earliest_date
    timeline_max = today
    if historical_mission_active:
        timeline_min = max(
            earliest_date,
            HISTORICAL_GAME_MISSION["window_start"],
        )
        timeline_max = min(
            today,
            HISTORICAL_GAME_MISSION["window_end"],
        )
        if not timeline_min <= default_date <= timeline_max:
            default_date = HISTORICAL_GAME_MISSION["initial_date"]

    st.markdown("#### Historical Lens 时点滑轨")
    st.caption(
        "像调节滑动变阻器一样移动截止日，再锁定时点生成快照。"
        "页面会复用缓存，避免重复下载同一段公开数据。"
    )
    selected_date = st.slider(
        "拖动历史研究截止日",
        value=default_date,
        min_value=timeline_min,
        max_value=timeline_max,
        step=timedelta(days=1),
        format="YYYY-MM-DD",
        key=date_input_key,
        help=(
            "若所选日期不是交易日，系统会使用该日期之前最近一个"
            "交易日；证据仍按真实公开日期过滤。"
        ),
    )
    historical_snapshot_locked = st.button(
        "锁定这个时点并生成研究快照",
        type="primary",
        width="stretch",
        key=f"{date_input_key}_submit",
        disabled=not _research_case_write_ready(),
    )
    if not _research_case_write_ready():
        st.caption("正在读取本机研究案件；读取完成后才允许锁定并保存时点。")
    st.caption(
        f"当前镜头日期：{selected_date.isoformat()}｜可调查范围："
        f"{timeline_min.isoformat()} — {timeline_max.isoformat()}"
    )

    if selected_event is not None:
        with st.container(border=True):
            st.markdown(f"#### 已核验重要时点｜{selected_event['title']}")
            st.caption(
                f"事件日期：{selected_event['event_date'].isoformat()}｜"
                f"公开日期：{selected_event['published_date'].isoformat()}｜"
                f"{selected_event['category']}｜证据等级 "
                f"{selected_event['evidence_grade']}"
            )
            st.write(selected_event["why_important"])
            st.link_button(
                "查看该时点的官方原始证据",
                selected_event["source_url"],
            )

    history_start = selected_date - timedelta(days=550)
    history_end = min(today, selected_date + timedelta(days=250))
    try:
        with st.spinner("正在建立历史信息快照……"):
            # Unadjusted prices prevent today's adjustment factor from leaking
            # later corporate actions into an earlier point-in-time view.
            market_frame = load_a_share_history(
                company["code"],
                history_start.isoformat(),
                history_end.isoformat(),
                "",
            )
            market_source = market_frame.attrs.get(
                "source",
                "公开行情适配器",
            )
            snapshot = calculate_historical_snapshot(
                market_frame,
                selected_date,
                source=str(market_source),
                adjustment="不复权",
            )
    except (DataSourceError, ValueError) as error:
        st.error(str(error))
        st.info(
            "公开行情源恢复后可直接重试。系统不会用今天的数据"
            "替代所选历史日期。"
        )
        show_product_footer()
        return

    st.subheader("当时的市场状态")
    first_row = st.columns(4)
    first_row[0].metric(
        "当时收盘价",
        f"¥{snapshot['latest_close']:,.2f}",
    )
    first_row[1].metric(
        "当日成交量",
        f"{snapshot['volume']:,.0f}",
    )
    first_row[2].metric(
        "当日换手率",
        _format_percent(snapshot["turnover"]),
    )
    first_row[3].metric(
        "近20交易日",
        _format_percent(snapshot["return_20d"]),
    )
    second_row = st.columns(4)
    second_row[0].metric(
        "近60交易日",
        _format_percent(snapshot["return_60d"]),
    )
    second_row[1].metric(
        "近250交易日",
        _format_percent(snapshot["return_250d"]),
    )
    second_row[2].metric(
        "年化历史波动率",
        _format_percent(snapshot["annualised_volatility"]),
    )
    second_row[3].metric(
        "近250日最大回撤",
        _format_percent(snapshot["max_drawdown"]),
    )
    st.caption(
        f"用户选择：{snapshot['requested_date']}｜实际采用交易日："
        f"{snapshot['effective_market_date']}｜{snapshot['adjustment']}日线｜"
        f"最多使用此前250个交易日计算｜来源：{snapshot['source']}。"
    )

    historical_chart_frame = slice_market_as_of(
        market_frame,
        selected_date,
    ).tail(180)
    figure = _build_kline_figure(historical_chart_frame, company)
    st.plotly_chart(
        figure,
        width="stretch",
        config={"displaylogo": False},
    )
    st.caption(
        "图表在历史截止线处结束，不包含截止日之后的价格。"
        "Historical Lens 默认使用不复权价格，避免后来复权因子进入过去。"
    )

    _show_verified_financial_history(company, selected_date)

    st.divider()
    st.subheader("当时已经公开的官方证据")
    announcement_start = selected_date - timedelta(days=550)
    announcement_end = min(today, selected_date + timedelta(days=180))
    evidence_result = None
    try:
        announcements = load_company_announcements(
            company["code"],
            announcement_start.isoformat(),
            announcement_end.isoformat(),
        )
    except (DataSourceError, ValueError):
        announcements = None

    if announcements is None:
        st.warning(
            "官方公告源暂时不可访问。市场快照仍然有效，"
            "公告证据不会由其他未经核验的内容替代。"
        )
    else:
        evidence_records = _announcement_evidence_records(announcements)
        evidence_result = filter_evidence_as_of(
            evidence_records,
            selected_date,
        )
        evidence_chain = build_event_evidence_chain(
            evidence_records,
            selected_date,
        )
        _show_event_evidence_chain(
            evidence_chain,
            event_context=(
                prefill_context
                if isinstance(prefill_context, str)
                else None
            ),
        )
        st.markdown("#### 其他当时已知的官方证据")
        accepted = evidence_result["accepted"]
        matched_source_ids = {
            item["source_id"] for item in evidence_chain["matches"]
        }
        other_accepted = [
            record
            for record in accepted
            if record["source_id"] not in matched_source_ids
        ]
        if not accepted:
            st.info("当前查询范围内，没有取得截止日前可展示的官方公告。")
        elif not other_accepted:
            st.info("当前可展示的官方公告已全部列入上方证据链。")
        for record in other_accepted[:8]:
            with st.container(border=True):
                text_column, link_column = st.columns([5, 1])
                with text_column:
                    st.markdown(f"**{record['title']}**")
                    published = record["published_date"]
                    published_text = (
                        published.isoformat()
                        if isinstance(published, date)
                        else str(published)
                    )
                    st.caption(
                        f"{published_text}｜{record['source_type']}｜"
                        "证据等级 A｜来源：巨潮资讯"
                    )
                with link_column:
                    st.link_button(
                        "查看原文 ↗",
                        record["source_url"],
                        width="stretch",
                    )

        known_announcements = announcements.loc[
            announcements["date"] <= selected_date
        ].copy()
        latest_known_report = select_latest_annual_report(
            known_announcements
        )
        if latest_known_report is not None:
            st.success(
                "当时最新可用的完整年度报告："
                f"{latest_known_report['title']}（发布于 "
                f"{latest_known_report['date'].isoformat()}）"
            )

        with st.expander("查看时间过滤审计"):
            st.write(
                f"取得证据 {evidence_result['input_count']} 条；"
                f"截止日内保留 {evidence_result['accepted_count']} 条；"
                f"因发布日期在截止日后排除 "
                f"{evidence_result['excluded_count']} 条。"
            )
            st.caption(
                "报告期早于截止日并不代表当时已经知道；"
                "系统以公开发布日期作为准入条件。"
            )

    if historical_snapshot_locked:
        _write_historical_snapshot_to_research_case(
            company,
            snapshot,
            evidence_result,
        )
    historical_writeback_error = st.session_state.pop(
        "_wfz_historical_case_writeback_error",
        None,
    )
    if isinstance(historical_writeback_error, str):
        st.error(historical_writeback_error)
    historical_writeback_notice = st.session_state.pop(
        "_wfz_historical_case_writeback_notice",
        None,
    )
    if isinstance(historical_writeback_notice, str):
        st.success(historical_writeback_notice)
        if st.button(
            "返回研究案件，查看五项结论更新",
            width="stretch",
            key=f"historical_return_to_case_{selected_date.isoformat()}",
        ):
            _switch_page("workspace")

    if historical_mission_active:
        mission_event = next(
            (
                event
                for event in flagship_events
                if event["event_id"]
                == HISTORICAL_GAME_MISSION["answer_event_id"]
            ),
            None,
        )
        mission_completed = (
            st.session_state.get("historical_game_mission_completed")
            == HISTORICAL_MISSION_ID
        )
        date_boundary_completed = (
            st.session_state.get(
                "historical_game_mission_date_completed"
            )
            == HISTORICAL_MISSION_ID
            or mission_completed
        )
        clock_boundary = None
        if mission_event is not None:
            try:
                clock_boundary = resolve_historical_mission_clock_boundary(
                    market_frame["date"].tolist(),
                    mission_event["published_date"],
                )
            except ValueError:
                clock_boundary = None
        st.divider()
        with st.container(border=True):
            st.caption("调查结论提交 · NO LIFE LOST")
            st.markdown("#### 第一步｜锁定目标证据的首次可见日")
            st.write(
                f"你当前锁定：**{selected_date.isoformat()}**。先检查上方"
                "官方证据和实际采用交易日，再提交结论。"
            )
            if mission_event is None:
                st.warning(
                    "任务所需的已核验事件暂时无法读取，本次不允许盲猜提交。"
                )
            elif mission_event["published_date"] <= selected_date:
                st.success(
                    "边界传感器：目标回购方案已经进入当前时点的官方证据集。"
                    "它是否刚刚出现，需要继续与前一日比较。"
                )
            else:
                st.info(
                    "边界传感器：目标回购方案尚未进入当前时点的官方证据集。"
                    "它可能尚未公开，也可能需要继续向后调查。"
                )
            if (
                mission_event is not None
                and not date_boundary_completed
                and st.button(
                    "锁定当前日期为调查答案",
                    type="primary",
                    width="stretch",
                    key=(
                        "submit_historical_game_mission_"
                        f"{selected_date.isoformat()}"
                    ),
                )
            ):
                evaluation = evaluate_historical_mission_date(
                    selected_date,
                    mission_event["published_date"],
                )
                if evaluation["is_correct"]:
                    st.session_state[
                        "historical_game_mission_date_completed"
                    ] = (
                        HISTORICAL_MISSION_ID
                    )
                    st.session_state["historical_game_mission_answer"] = (
                        selected_date.isoformat()
                    )
                    st.session_state[
                        "historical_game_mission_reasoning_attempt"
                    ] = 0
                    st.rerun()
                else:
                    st.warning(evaluation["feedback"])

            if date_boundary_completed and not mission_completed:
                st.success(
                    "第一步通过｜你已经找到目标证据第一次进入历史快照的"
                    "日期。找到日期还不等于理解时间边界，请完成最后判断。"
                )

                if clock_boundary is None:
                    st.warning(
                        "当前行情不足，无法同时核验公告前后两个交易时点。"
                        "本次不允许盲猜，也不会扣除生命。"
                    )
                else:
                    attempt_index = int(
                        st.session_state.get(
                            "historical_game_mission_reasoning_attempt",
                            0,
                        )
                    )
                    reasoning_question = (
                        build_historical_mission_reasoning_question(
                            clock_boundary,
                            attempt_index,
                        )
                    )
                    reasoning_feedback = st.session_state.pop(
                        "historical_game_mission_reasoning_feedback",
                        None,
                    )
                    if isinstance(reasoning_feedback, str):
                        st.warning(reasoning_feedback)

                    st.markdown("#### 第二步｜对齐两只时钟")
                    st.caption(
                        "请同时核对证据公开日、页面实际采用交易日，以及"
                        "行情时钟下一次跳动的日期。六项答案只有一项完整"
                        "守住时间与因果边界。"
                    )
                    with st.form(
                        key=reasoning_question["question_id"],
                        border=True,
                    ):
                        st.write(reasoning_question["prompt"])
                        selected_reasoning = st.radio(
                            "选择唯一完整且严谨的调查结论",
                            options=reasoning_question["options"],
                            index=None,
                            key=(
                                "historical_game_mission_reasoning_answer_"
                                f"{attempt_index}"
                            ),
                        )
                        reasoning_submitted = st.form_submit_button(
                            "提交最终调查结论",
                            type="primary",
                            width="stretch",
                        )

                    if reasoning_submitted:
                        if selected_reasoning is None:
                            st.warning("请先选择一项结论。空白提交不会扣除生命。")
                        else:
                            reasoning_evaluation = (
                                evaluate_historical_mission_reasoning(
                                    selected_reasoning,
                                    reasoning_question,
                                )
                            )
                            if reasoning_evaluation["is_correct"]:
                                st.session_state[
                                    "historical_game_mission_completed"
                                ] = HISTORICAL_MISSION_ID
                                st.session_state[
                                    "historical_game_mission_reasoning"
                                ] = selected_reasoning
                                st.session_state["cash_case_stage"] = (
                                    "migration_completed"
                                )
                                st.rerun()
                            st.session_state[
                                "historical_game_mission_reasoning_attempt"
                            ] = attempt_index + 1
                            st.session_state[
                                "historical_game_mission_reasoning_feedback"
                            ] = reasoning_evaluation["feedback"]
                            st.rerun()

            if mission_completed:
                st.success(
                    "首案完整通关｜9月20日的复盘越过了信息截止线；"
                    "9月21日是证据公开日，行情仍停在9月20日，下一交易日"
                    "是9月23日。后续涨跌不能自动证明公告造成了变化。"
                )
                if st.button(
                    "调查完成｜进入首案封存",
                    width="stretch",
                    key="return_to_game_after_historical_mission",
                ):
                    _switch_page("game")

    st.divider()
    st.subheader("历史快照边界")
    st.markdown(
        "- **已确认：** 上方行情只使用历史截止日前的数据；\n"
        "- **可追溯：** 公告保留发布日期、类别和官方原文链接；\n"
        "- **仍未知：** 页面不把截止日后的价格或公告写进当时判断；\n"
        "- **解释限制：** 同期涨跌不能自动证明由某一公告造成。"
    )

    reveal_key = (
        f"historical_reveal_{company['code']}_{selected_date.isoformat()}"
    )
    if st.button(
        "揭示后来1、3、6个月的市场表现",
        type="primary",
        width="stretch",
        key=f"{reveal_key}_button",
    ):
        st.session_state[reveal_key] = True

    if st.session_state.get(reveal_key, False):
        outcomes = calculate_later_outcomes(
            market_frame,
            selected_date,
        )
        outcome_columns = st.columns(3)
        for column, outcome in zip(
            outcome_columns,
            outcomes,
            strict=True,
        ):
            with column:
                with st.container(border=True):
                    st.markdown(f"#### {outcome['label']}")
                    if outcome["status"] == "insufficient_future_data":
                        st.info("后来行情数据尚不足。")
                        continue
                    st.metric(
                        "区间收益",
                        _format_percent(outcome["return_since_base"]),
                    )
                    st.write(
                        f"结果日：{outcome['outcome_date']}  "
                        f"收盘：¥{outcome['outcome_close']:,.2f}"
                    )
                    st.caption(
                        "期间最高相对收益："
                        f"{_format_percent(outcome['maximum_gain'])}｜"
                        "期间最大回撤："
                        f"{_format_percent(outcome['maximum_drawdown'])}"
                    )
        st.warning(
            "后来表现只用于检验和复盘，不证明此前信息与涨跌存在因果关系，"
            "也不构成买入、卖出或持有建议。"
        )

    show_product_footer()


def render_methodology_page() -> None:
    """Explain source priority, calculation boundaries, and known limits."""
    apply_product_theme()
    show_compact_page_header(
        "12 / 负责任 AI 与控制 · RESPONSIBLE AI & CONTROLS",
        "负责任 AI、方法与控制",
        "公开说明数字由谁计算、证据如何追溯、历史信息怎样隔离，"
        "以及自动流程在什么情况下必须停止并交给人工复核。",
    )
    with st.container(border=True):
        st.subheader("五项不可绕过的控制")
        st.markdown(
            "- **数字控制**：财务数字、比率和市场指标由 Python 计算；"
            "AI 不得编造、补零或重新计算关键数字。\n"
            "- **来源控制**：年报数字保留原值、单位、会计口径、官方链接"
            "和 PDF 页码；缺少来源时不升级为已核验证据。\n"
            "- **时间控制**：Historical Lens 只接收截止日当时已经公开的"
            "证据，后来行情与当时判断分开计算。\n"
            "- **失败控制**：数据源、PDF 或校验失败会明确显示；系统不拿"
            "旧样例、新闻摘要或 AI 猜测填补。\n"
            "- **人工控制**：自动提取只生成候选。用户必须确认、修改或"
            "驳回关键字段，才能进入可导出的研究底稿。"
        )
        st.caption(
            "当前 PDF 资源边界：手工上传 32 MB；经官方来源校验的按需报告"
            " 45 MB；单进程一次只解析一份，超过 1,000 页或 800 万字符"
            "时整份停止。"
        )
    with st.container(border=True):
        st.subheader("数据来源优先级")
        st.markdown(
            "1. 巨潮资讯、上交所、深交所、北交所等官方披露；\n"
            "2. 经过字段校验的公开历史行情；\n"
            "3. 公司投资者关系页面；\n"
            "4. 媒体新闻仅作为后续补充，不替代官方公告。"
        )
    with st.container(border=True):
        st.subheader("确定性计算与AI分工")
        st.write(
            "财务比率、收益率、波动率、最大回撤和移动平均线全部由"
            "Python计算；异常交易日扫描同样由固定规则完成。"
            "AI只允许基于已经核验的数字和原文证据生成解释，"
            "不得自行补充财务数字或把异常日改写成买卖信号。"
        )
    with st.container(border=True):
        st.subheader("Historical Lens 时间隔离")
        st.write(
            "历史回看只允许使用发布日期不晚于所选截止日的证据。"
            "当时可见信息与后来1、3、6个月表现由不同函数计算，"
            "防止把未来数据带回过去。异动—公告证据链只检查所选日期"
            "及此前六个自然日的官方披露，并保留日期间隔；"
            "时间接近不会被解释为股价变化的原因。"
        )
    with st.container(border=True):
        st.subheader("已知限制")
        st.write(
            "公开数据源可能出现限速、暂时不可访问或字段变化；"
            "扫描版年报可能需要OCR；银行、保险与普通工业企业的报表结构"
            "不同，需要分行业验证。数据不足时系统应明确提示，而不是返回0。"
        )
    with st.container(border=True):
        st.subheader("产品用途")
        st.write(
            "本产品帮助个人投资者、初级分析人员和金融学生完成上市公司"
            "第一轮研究：从一个公司名称或股票代码开始，连接公开行情、"
            "公告和年报，计算关键指标，识别值得继续核验的问题，并输出"
            "附有来源、页码和证据缺口的研究底稿。它减少前期资料整理与"
            "重复计算，让研究过程更一致、更容易复核，但不替代商业数据库、"
            "专业判断或尽职调查，也不提供个性化投资建议。"
        )
    show_chinese_user_guide()
    show_product_footer()


def render_financial_trend_page() -> None:
    """Render audited cross-year trends for supported A-share cases."""
    apply_product_theme()
    _sync_research_case_store()
    show_compact_page_header(
        "09 / 财务趋势实验室 · FINANCIAL TREND LAB",
        "财务趋势实验室",
        "把多年官方年报放在同一口径下，观察收入、利润、经营现金和"
        "负债结构变化，并保留报告版本、公开日期和原始页码。",
    )

    try:
        catalog_audit = audit_financial_history_catalog()
    except ValueError as error:
        st.error(f"已核验公司接入清单未通过检查：{error}")
        show_product_footer()
        return
    verified_cases = catalog_audit["cases"]
    case_by_code = {
        case["company_code"]: case for case in verified_cases
    }

    company = _selected_company()
    if company is None:
        company = _company_identity_from_financial_case(verified_cases[0])
        _store_selected_company(company)
        st.info(
            "尚未选择公司，已载入首个已核验案例："
            f"{company['name']}。"
        )

    _show_company_banner(company)
    with st.expander("搜索其他A股公司"):
        searched = _render_company_search(key_prefix="financial_trend_search", navigate_on_success=False)
        if searched and searched["code"] != company["code"]:
            st.rerun()
    if company["code"] not in case_by_code:
        covered_names = "、".join(
            case["company_name"] for case in verified_cases
        )
        st.info(
            f"独立的多年年报页码基准目前覆盖{covered_names}。"
            "当前公司可在下方使用多年公开源分析；不会把公开源候选升级为已核验数据。"
        )
        _render_public_financial_panel(company, key_prefix="public_trend")
        show_product_footer()
        return

    verified_company_options = {
        f"{case['company_name']}｜{case['canonical_code']}": case
        for case in verified_cases
    }
    option_labels = list(verified_company_options)
    current_label = next(
        label for label, case in verified_company_options.items()
        if case["company_code"] == company["code"]
    )
    selected_label = st.selectbox(
        "切换已核验公司",
        options=option_labels,
        index=option_labels.index(current_label),
        key="verified_financial_company_selector",
    )
    selected_case = verified_company_options[selected_label]
    selected_code = selected_case["company_code"]
    if selected_code != company["code"]:
        _store_selected_company(
            _company_identity_from_financial_case(selected_case)
        )
        st.rerun()

    st.success(
        "标准化接入检查通过："
        f"{catalog_audit['company_count']} 家公司｜"
        f"{catalog_audit['financial_period_count']} 个财务年度｜"
        f"{catalog_audit['publication_vintage_count']} 个公开报告版本。"
    )
    with st.expander("查看已核验公司接入清单"):
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "公司": case["company_name"],
                        "股票代码": case["canonical_code"],
                        "核验年度": (
                            f"{case['coverage_start_year']}—"
                            f"{case['coverage_end_year']}"
                        ),
                        "年度数": case["verified_periods"],
                        "最近复核": case["reviewed_on"].isoformat(),
                        "状态": "自动检查通过",
                    }
                    for case in verified_cases
                ]
            ),
            hide_index=True,
            width="stretch",
        )
        st.caption(
            "新增公司必须同时通过身份、连续年度、官方 HTTPS 来源、"
            "报告页码、金额和会计版本检查，才会自动出现在上方列表。"
        )

    try:
        result = select_financial_history_as_of(
            load_verified_financial_history(company["code"]),
            date.today(),
        )
        review = build_financial_trend_review(result["points"])
    except ValueError as error:
        st.warning(str(error))
        show_product_footer()
        return

    summary_columns = st.columns(4)
    summary_columns[0].metric(
        "已核验年度",
        f"{review['period_count']}个",
        f"{review['start_year']}—{review['end_year']}",
        delta_color="off",
    )
    summary_columns[1].metric(
        "营业收入复合年变化",
        _format_percent(review["revenue_cagr"]),
        "只使用首末已核验年度",
        delta_color="off",
    )
    summary_columns[2].metric(
        "归母净利润复合年变化",
        _format_percent(review["net_profit_cagr"]),
        "只使用首末已核验年度",
        delta_color="off",
    )
    summary_columns[3].metric(
        "经营现金流复合年变化",
        _format_percent(review["operating_cash_flow_cagr"]),
        "只使用首末已核验年度",
        delta_color="off",
    )
    st.caption(
        "复合年变化率使用首个与最后一个已核验完整年度计算，"
        "不会把中间波动隐藏成未来预测。"
    )

    st.subheader("跨年结构观察")
    structure_columns = st.columns(3)
    with structure_columns[0]:
        with st.container(border=True):
            st.markdown("#### 收入—利润")
            st.write(review["growth_alignment"])
            st.caption("比较最新年度收入与归母净利润同比方向。")
    with structure_columns[1]:
        with st.container(border=True):
            st.markdown("#### 利润—经营现金")
            st.write(review["cash_alignment"])
            st.caption("比较最新年度利润与经营现金流同比方向。")
    with structure_columns[2]:
        with st.container(border=True):
            st.markdown("#### 报告版本审计")
            st.write(f"追溯调整版本 {review['restatement_count']} 个")
            st.caption("调整后的历史数字只从其公开日期起生效。")

    for observation in review["observations"]:
        st.markdown(f"- {observation}")
    st.warning(review["limitation"])

    _show_verified_financial_history(company, date.today())
    with st.expander("补充查询当前公开财务版本（与已核验基准分开）"):
        _render_public_financial_panel(company, key_prefix="public_trend")
    show_product_footer()


def render_financial_anomaly_explanation_page() -> None:
    """Explain one verified financial divergence through a cash-flow bridge."""
    apply_product_theme()
    _sync_research_case_store()
    show_compact_page_header(
        "11 / 财务异常解释 · FINANCIAL EXPLANATION AGENT",
        "财务异常解释 Agent",
        "从“指标为什么不同向”出发，用已核验年报逐项勾稽；"
        "已证实的算术桥接与待核查的业务原因分开展示。",
    )
    current_company = _selected_company()
    if current_company is not None:
        _show_company_banner(current_company)
        _render_public_financial_panel(current_company, key_prefix="public_anomaly")
        st.divider()
    else:
        st.info("先选择任意A股公司可进行公开财务方向检查；下方保留已核验的现金流桥案例。")
        if _render_company_search(key_prefix="financial_anomaly_search", navigate_on_success=False):
            st.rerun()
    st.subheader("已核验现金流桥 · 参考案例")

    try:
        reviews = []
        for components in load_financial_anomaly_cases():
            company_code = components[0]["company_code"]
            points = select_financial_history_as_of(
                load_verified_financial_history(company_code),
                date.today(),
            )["points"]
            reviews.append(
                build_financial_anomaly_review(points, components)
            )
    except ValueError as error:
        st.error(f"财务异常证据未通过检查：{error}")
        show_product_footer()
        return

    case_options = {
        (
            f"{item['company_name']}｜{item['canonical_code']}｜"
            f"{item['period_year']} 年经营现金流背离"
        ): item
        for item in reviews
    }
    selected_case = st.selectbox(
        "选择已核验异常案例",
        options=list(case_options),
        key="financial_anomaly_case_selector",
    )
    review = case_options[selected_case]
    st.info(
        f"当前收录 {len(reviews)} 个受控案例："
        + "、".join(
            f"{item['company_name']} {item['period_year']} 年"
            for item in reviews
        )
        + "。"
        "运行时不下载整份 PDF，不需要付费 API。"
    )

    signal_columns = st.columns(3)
    signal_columns[0].metric(
        "营业收入同比",
        _format_percent(review["revenue_growth"]),
        "已核验趋势数据",
        delta_color="off",
    )
    signal_columns[1].metric(
        "归母净利润同比",
        _format_percent(review["attributable_net_profit_growth"]),
        "已核验趋势数据",
        delta_color="off",
    )
    signal_columns[2].metric(
        "经营现金流同比",
        _format_percent(review["operating_cash_flow_growth"]),
        "已核验趋势数据",
        delta_color="off",
    )
    if review["signal_detected"]:
        st.warning(f"规则识别：**{review['signal_label']}**。")
    else:
        st.info(f"规则识别：{review['signal_label']}。")

    st.subheader("四步解释链")
    trace_columns = st.columns(4)
    trace_items = (
        ("① 异常扫描", "方向背离规则已触发"),
        (
            "② 年报勾稽",
            f"{len(review['drivers'])} 项调节数据与经营现金一致",
        ),
        ("③ 贡献排名", "按同比影响绝对值排序"),
        ("④ 边界审计", "业务原因留在待核查区"),
    )
    for column, (title, text) in zip(
        trace_columns,
        trace_items,
        strict=True,
    ):
        with column:
            with st.container(border=True):
                st.markdown(f"#### {title}")
                st.caption(text)

    st.subheader("已证实｜现金流桥接")
    for finding in review["confirmed_findings"]:
        st.markdown(f"- {finding}")
    st.success(
        "勾稽通过："
        f"{review['period_year']} 年 "
        f"{_format_optional_cny_100m(review['bridge_current_total'])}｜"
        f"{review['comparison_year']} 年 "
        f"{_format_optional_cny_100m(review['bridge_comparison_total'])}｜"
        "同比变化 "
        f"{_format_optional_cny_100m(review['bridge_change_total'])}。"
    )

    driver_rows = [
        {
            "排名": driver["rank"],
            "现金流调节项": driver["component_label"],
            "对同比变化的方向": driver["direction"],
            f"{review['comparison_year']}（亿元）": round(
                driver["comparison_value"] / 100_000_000,
                2,
            ),
            f"{review['period_year']}（亿元）": round(
                driver["current_value"] / 100_000_000,
                2,
            ),
            "同比贡献（亿元）": round(
                driver["change_contribution"] / 100_000_000,
                2,
            ),
        }
        for driver in review["drivers"]
    ]
    st.dataframe(
        pd.DataFrame(driver_rows),
        hide_index=True,
        width="stretch",
    )
    st.caption(
        "“同比贡献”是各调节项当期值减上年值。"
        "负数表示拉低经营现金流的同比变化，不等于利空。"
    )

    st.subheader("待进一步核查｜不冒充已证实原因")
    for question in review["unresolved_questions"]:
        st.markdown(f"- {question}")

    with st.container(border=True):
        source_column, action_column = st.columns([4, 1])
        with source_column:
            st.markdown(f"**{review['report_title']}**")
            st.caption(
                f"年报第 {review['source_page']} 页｜"
                f"证据等级 {review['evidence_grade']}｜"
                "人工核验通过｜原报告单位千元，页面统一换算为元"
            )
        with action_column:
            st.link_button(
                "查看官方年报 ↗",
                review["source_url"],
                width="stretch",
            )

    report_html = build_financial_anomaly_report_html(review)
    st.download_button(
        "下载财务异常解释报告（HTML）",
        data=report_html.encode("utf-8"),
        file_name=(
            f"{review['company_code']}_{review['period_year']}"
            "_financial_anomaly_explanation.html"
        ),
        mime="text/html",
        width="stretch",
    )
    st.warning(review["limitation"])
    show_product_footer()


def render_cross_company_comparison_page() -> None:
    """Render a common-year comparison with audited industry boundaries."""
    apply_product_theme()
    show_compact_page_header(
        "10 / 跨公司横向比较 · CROSS-COMPANY COMPARISON",
        "跨公司横向比较工作台",
        "在共同财务年度下比较已核验的规模、增长、盈利、经营现金和"
        "负债结构，同时保留每家公司的官方年报页码。",
    )
    mode = st.radio("比较数据范围", ["已核验案例", "任意A股公开数据（待核验）"], horizontal=True)
    if mode == "任意A股公开数据（待核验）":
        _render_public_company_comparison()
        show_product_footer()
        return

    try:
        catalog_audit = audit_financial_history_catalog()
        industry_audit = audit_company_industry_catalog(
            catalog_audit["cases"]
        )
    except ValueError as error:
        st.error(f"公司或行业接入清单未通过检查：{error}")
        show_product_footer()
        return

    industry_profiles = industry_audit["profiles"]
    industry_by_code = {
        profile["company_code"]: profile
        for profile in industry_profiles
    }

    case_options = {
        f"{case['company_name']}｜{case['canonical_code']}": case
        for case in catalog_audit["cases"]
    }
    selected_labels = st.multiselect(
        "选择比较公司（至少2家）",
        options=list(case_options),
        default=list(case_options),
        key="cross_company_comparison_selector",
    )
    if len(selected_labels) < 2:
        st.info("请至少选择两家已核验公司，才能建立共同年度比较。")
        show_product_footer()
        return

    selected_cases = [case_options[label] for label in selected_labels]
    points_by_code = {}
    cutoff = date.today()
    try:
        for case in selected_cases:
            result = select_financial_history_as_of(
                load_verified_financial_history(case["company_code"]),
                cutoff,
            )
            points_by_code[case["company_code"]] = result["points"]
        initial_comparison = build_cross_company_comparison(
            selected_cases,
            points_by_code,
            industry_profiles=industry_profiles,
        )
    except ValueError as error:
        st.warning(str(error))
        show_product_footer()
        return

    year_options = sorted(
        initial_comparison["common_years"],
        reverse=True,
    )
    selection_signature = "_".join(
        case["company_code"] for case in selected_cases
    )
    selected_year = st.selectbox(
        "共同财务年度",
        options=year_options,
        index=0,
        key=f"cross_company_comparison_year_{selection_signature}",
    )
    comparison = build_cross_company_comparison(
        selected_cases,
        points_by_code,
        selected_year,
        industry_profiles=industry_profiles,
    )
    rows = comparison["rows"]

    if comparison["is_same_peer_group"]:
        st.success(
            f"行业边界检查通过：**{comparison['scope_label']}**。"
            "这只是同行组候选，仍需继续核查业务分部和会计口径。"
        )
    else:
        st.warning(
            f"当前选择覆盖 {comparison['industry_group_count']} 个研究同行组，"
            f"因此属于 **{comparison['scope_label']}**。"
            "页面不会生成跨行业综合优劣分数。"
        )
    st.success(
        "共同年度检查通过："
        f"{comparison['company_count']} 家公司｜"
        f"{comparison['selected_year']} 财务年度｜"
        f"{len(rows)} 份 A 级官方年报证据。"
    )

    st.subheader("行业证据与同行组状态")
    st.caption(
        "披露行业来自公司官方年报；研究同行组是本产品为可比性建立的"
        "更窄标签，不等同于监管机构的估值分类。"
    )
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "公司": case["company_name"],
                    "年报披露行业": industry_by_code[
                        case["company_code"]
                    ]["disclosed_industry"],
                    "研究同行组": industry_by_code[
                        case["company_code"]
                    ]["peer_group_name"],
                    "分类依据": industry_by_code[
                        case["company_code"]
                    ]["classification_basis"],
                    "年报证据页": industry_by_code[
                        case["company_code"]
                    ]["source_page"],
                    "证据等级": industry_by_code[
                        case["company_code"]
                    ]["evidence_grade"],
                }
                for case in selected_cases
            ]
        ),
        hide_index=True,
        width="stretch",
    )
    st.markdown("#### 已核验同行组覆盖")
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "研究同行组": coverage["peer_group_name"],
                    "已核验公司": "、".join(coverage["company_names"]),
                    "公司数量": coverage["company_count"],
                    "同行候选状态": (
                        "可用"
                        if coverage["ready"]
                        else f"尚缺 {coverage['companies_needed']} 家"
                    ),
                }
                for coverage in industry_audit["coverage"]
            ]
        ),
        hide_index=True,
        width="stretch",
    )
    ready_groups = [
        coverage["peer_group_name"]
        for coverage in industry_audit["coverage"]
        if coverage["ready"]
    ]
    if ready_groups:
        st.success(
            "已建立同行组候选覆盖："
            + "、".join(ready_groups)
            + "。选择同组公司后，页面仍会提醒继续核查业务分部和会计口径。"
        )
    else:
        st.info(
            "当前每个研究同行组只有 1 家已核验公司，因此尚无可称为"
            "同行组候选的组合。下一步需要为其中一个组补充至少 1 家公司，"
            "并按相同页码和单位规则核验多年年报。"
        )

    summary_columns = st.columns(4)
    summary_columns[0].metric("共同财务年度", str(selected_year))
    summary_columns[1].metric("比较公司", f"{len(rows)}家")
    summary_columns[2].metric("官方年报", f"{len(rows)}份")
    summary_columns[3].metric(
        "最近公开日期",
        max(row["published_date"] for row in rows),
    )

    st.subheader("同口径指标表")
    st.caption(
        "规模指标统一换算为人民币亿元；相对位置只与当前所选样本的"
        "中位数比较，不表示利好、利空或质量高低。"
    )
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "公司": row["company_name"],
                    "股票代码": row["canonical_code"],
                    "研究同行组": industry_by_code[
                        row["company_code"]
                    ]["peer_group_name"],
                    "营业收入（亿元）": round(
                        row["revenue"] / 100_000_000,
                        2,
                    ),
                    "归母净利润（亿元）": round(
                        row["net_profit"] / 100_000_000,
                        2,
                    ),
                    "经营现金（亿元）": round(
                        row["operating_cash_flow"] / 100_000_000,
                        2,
                    ),
                    "收入同比": _format_percent(row["revenue_growth"]),
                    "利润同比": _format_percent(row["net_profit_growth"]),
                    "经营现金同比": _format_percent(
                        row["operating_cash_flow_growth"]
                    ),
                    "归母净利率": _format_percent(row["net_margin"]),
                    "现金/利润": f"{row['cash_conversion']:.2f}倍",
                    "负债占资产": _format_percent(
                        row["liabilities_to_assets"]
                    ),
                    "净利率样本位置": row["net_margin_position"],
                    "负债率样本位置": row[
                        "liabilities_to_assets_position"
                    ],
                }
                for row in rows
            ]
        ),
        hide_index=True,
        width="stretch",
    )

    chart_columns = st.columns(2)
    with chart_columns[0]:
        st.markdown("#### 规模比较｜人民币亿元")
        scale_frame = pd.DataFrame(
            {
                row["company_name"]: {
                    "营业收入": row["revenue"] / 100_000_000,
                    "归母净利润": row["net_profit"] / 100_000_000,
                    "经营现金": row["operating_cash_flow"] / 100_000_000,
                }
                for row in rows
            }
        ).T
        st.bar_chart(scale_frame, height=330, width="stretch")
    with chart_columns[1]:
        st.markdown("#### 结构比较｜百分比")
        ratio_frame = pd.DataFrame(
            {
                row["company_name"]: {
                    "归母净利率": row["net_margin"] * 100,
                    "负债占总资产": row["liabilities_to_assets"] * 100,
                }
                for row in rows
            }
        ).T
        st.bar_chart(ratio_frame, height=330, width="stretch")

    st.markdown("#### 同比变化｜百分比")
    growth_frame = pd.DataFrame(
        {
            row["company_name"]: {
                "营业收入": (
                    row["revenue_growth"] * 100
                    if row["revenue_growth"] is not None
                    else None
                ),
                "归母净利润": (
                    row["net_profit_growth"] * 100
                    if row["net_profit_growth"] is not None
                    else None
                ),
                "经营现金": (
                    row["operating_cash_flow_growth"] * 100
                    if row["operating_cash_flow_growth"] is not None
                    else None
                ),
            }
            for row in rows
        }
    ).T
    st.bar_chart(growth_frame, height=330, width="stretch")
    st.caption(
        "三张图分别回答规模、结构和同比变化问题，避免把不同单位混进"
        "同一个综合得分。"
    )

    selected_peer_codes = {
        industry_by_code[row["company_code"]]["peer_group_code"]
        for row in rows
    }
    if comparison["is_same_peer_group"] and selected_peer_codes == {"baijiu"}:
        try:
            baijiu_records = load_baijiu_operating_quality()
        except ValueError as error:
            st.warning(f"白酒经营质量证据未通过检查：{error}")
        else:
            verified_baijiu_years = sorted(
                {
                    record["period_year"]
                    for record in baijiu_records
                }.intersection(comparison["common_years"])
            )
            if selected_year not in verified_baijiu_years:
                st.info(
                    "白酒经营质量增量指标已核验2023—2025年度；"
                    "更早年度仍保留通用横向比较，不混用未经复核的数据。"
                )
            else:
                try:
                    baijiu_quality = build_baijiu_operating_quality(
                        rows,
                        baijiu_records,
                    )
                    baijiu_history_rows = []
                    for history_year in verified_baijiu_years:
                        history_comparison = build_cross_company_comparison(
                            selected_cases,
                            points_by_code,
                            history_year,
                            industry_profiles=industry_profiles,
                        )
                        history_quality = build_baijiu_operating_quality(
                            history_comparison["rows"],
                            baijiu_records,
                        )
                        baijiu_history_rows.extend(history_quality["rows"])
                except ValueError as error:
                    st.warning(f"白酒经营质量证据未通过检查：{error}")
                else:
                    st.subheader(f"白酒经营质量透视｜{selected_year}")
                    st.caption(
                        "该面板只在已核验白酒同行组和共同年度下启用。"
                        "所有比率由 Python 根据合并年报原值计算，不生成综合分数。"
                    )
                    st.dataframe(
                        pd.DataFrame(
                            [
                                {
                                    "公司": row["company_name"],
                                    "合并毛利率": _format_percent(
                                        row["gross_margin"]
                                    ),
                                    "存货（亿元）": round(
                                        row["inventory"] / 100_000_000,
                                        2,
                                    ),
                                    "存货/总资产": _format_percent(
                                        row["inventory_to_assets"]
                                    ),
                                    "存货同比": _format_percent(
                                        row["inventory_growth"]
                                    ),
                                    "合同负债（亿元）": round(
                                        row["contract_liabilities"]
                                        / 100_000_000,
                                        2,
                                    ),
                                    "合同负债/收入": _format_percent(
                                        row[
                                            "contract_liabilities_to_revenue"
                                        ]
                                    ),
                                    "合同负债同比": _format_percent(
                                        row["contract_liabilities_growth"]
                                    ),
                                    "经营现金/归母净利": (
                                        f"{row['cash_conversion']:.2f}倍"
                                    ),
                                }
                                for row in baijiu_quality["rows"]
                            ]
                        ),
                        hide_index=True,
                        width="stretch",
                    )

                    st.markdown("#### 白酒结构指标｜百分比")
                    baijiu_ratio_frame = pd.DataFrame(
                        {
                            row["company_name"]: {
                                "合并毛利率": row["gross_margin"] * 100,
                                "存货/总资产": (
                                    row["inventory_to_assets"] * 100
                                ),
                                "合同负债/收入": (
                                    row[
                                        "contract_liabilities_to_revenue"
                                    ]
                                    * 100
                                ),
                            }
                            for row in baijiu_quality["rows"]
                        }
                    ).T
                    st.bar_chart(
                        baijiu_ratio_frame,
                        height=330,
                        width="stretch",
                    )
                    for observation in baijiu_quality["observations"]:
                        st.markdown(f"- {observation}")

                    history_start = min(verified_baijiu_years)
                    history_end = max(verified_baijiu_years)
                    st.markdown(
                        f"#### {history_start}—{history_end}经营质量趋势"
                    )
                    st.caption(
                        "每条线只连接同一公司的已审计年度数据；"
                        "趋势用于观察变化，不代表预测或质量排名。"
                    )

                    def _baijiu_history_frame(
                        field_name: str,
                    ) -> pd.DataFrame:
                        return (
                            pd.DataFrame(
                                [
                                    {
                                        "年度": row["period_year"],
                                        "公司": row["company_name"],
                                        "数值": row[field_name] * 100,
                                    }
                                    for row in baijiu_history_rows
                                ]
                            )
                            .pivot(
                                index="年度",
                                columns="公司",
                                values="数值",
                            )
                            .sort_index()
                        )

                    history_columns = st.columns(3)
                    history_specs = (
                        ("合并毛利率｜%", "gross_margin"),
                        ("存货/总资产｜%", "inventory_to_assets"),
                        (
                            "合同负债/收入｜%",
                            "contract_liabilities_to_revenue",
                        ),
                    )
                    for column, (label, field_name) in zip(
                        history_columns,
                        history_specs,
                    ):
                        with column:
                            st.markdown(f"##### {label}")
                            st.line_chart(
                                _baijiu_history_frame(field_name),
                                height=280,
                                width="stretch",
                            )

                    with st.expander(
                        "查看2023—2025历史指标的年报页码"
                    ):
                        st.dataframe(
                            pd.DataFrame(
                                [
                                    {
                                        "年度": row["period_year"],
                                        "公司": row["company_name"],
                                        "利润表页": row[
                                            "income_statement_page"
                                        ],
                                        "存货页": row["inventory_page"],
                                        "合同负债页": row[
                                            "contract_liabilities_page"
                                        ],
                                        "证据等级": row["evidence_grade"],
                                        "口径说明": row["notes"],
                                    }
                                    for row in baijiu_history_rows
                                ]
                            ),
                            hide_index=True,
                            width="stretch",
                        )
                    st.warning(baijiu_quality["limitation"])

    st.subheader("规则化观察")
    for observation in comparison["observations"]:
        st.markdown(f"- {observation}")

    with st.expander("查看共同年度的官方年报证据", expanded=True):
        basis_labels = {
            "original": "首次披露",
            "restated": "追溯调整后",
            "reported": "本期披露",
        }
        for row in rows:
            with st.container(border=True):
                evidence_text, evidence_link = st.columns([5, 1])
                with evidence_text:
                    st.markdown(
                        f"**{row['company_name']}｜{row['canonical_code']}｜"
                        f"{basis_labels[row['accounting_basis']]}**"
                    )
                    st.caption(
                        f"{row['report_title']}｜公开日期 "
                        f"{row['published_date']}｜主要数据第 "
                        f"{row['summary_page']} 页｜合并负债第 "
                        f"{row['balance_sheet_page']} 页｜证据等级 A"
                    )
                    if row["notes"]:
                        st.caption(row["notes"])
                with evidence_link:
                    st.link_button(
                        "查看年报 ↗",
                        row["source_url"],
                        width="stretch",
                    )

    st.warning(comparison["limitation"])
    st.caption(
        f"时间隔离审计：比较截止日为 {cutoff.isoformat()}；"
        "只有该日期以前已经公开的年报版本可以参与共同年度计算。"
    )
    show_product_footer()


def _process_onboarding_report(
    company: Mapping[str, object],
    report: AnnualReportCandidate,
) -> CandidateReportResult:
    """Process one report and release its large temporary objects immediately."""
    pdf_bytes: bytes | None = None
    extracted_pages: list[ExtractedPage] | None = None
    try:
        pdf_bytes = download_official_pdf(
            report["url"],
            max_bytes=ONBOARDING_PDF_MAX_BYTES,
        )
        extracted_pages = extract_pdf_pages(
            pdf_bytes,
            max_bytes=ONBOARDING_PDF_MAX_BYTES,
            include_financial_geometry=True,
            financial_report_year=report['report_year'],
        )
        return build_candidate_report_result(
            company,
            report,
            pdf_bytes,
            extracted_pages,
        )
    finally:
        # Never keep a complete annual report in Streamlit session state.
        del pdf_bytes, extracted_pages
        gc.collect()


def _show_pdf_text_adjustments(result) -> None:
    """Keep original/derived signs visible wherever a candidate is reviewed."""
    report = result.get('report', result)
    identity_evidence = report.get('annual_identity_evidence', {})
    if isinstance(identity_evidence, Mapping) and identity_evidence:
        with st.expander('查看年报年度与主体读取依据'):
            st.write('由报告期定义、公司信息、财务报表封面及三表交叉确认；未使用OCR，仍需人工复核。')
            for evidence_index, item in enumerate(identity_evidence.get('sources', [])[:10], 1):
                if not isinstance(item, Mapping):
                    continue
                page = item.get('page_number')
                st.caption(f'PDF第{page}页原始文字')
                st.code(str(item.get('excerpt', ''))[:2000], language='text')
                url = str(report.get('source_url', ''))
                if type(page) is int and page > 0 and is_allowed_disclosure_url(url):
                    st.link_button(f'查看年度与主体原件第{page}页（依据{evidence_index}）', url.split('#', 1)[0] + f'#page={page}')
    native_readings = result.get('pdf_native_text_recoveries', report.get('pdf_native_text_recoveries', []))
    if isinstance(native_readings, list) and native_readings:
        with st.expander('查看PDF文字读取依据'):
            st.write('PDF替代文字与页面不一致；按页面原生字形读取，未使用OCR。默认文字与读取结果均保留，仍需人工复核。')
            for item in native_readings[:6]:
                if not isinstance(item, Mapping):
                    continue
                page = item.get('page_number')
                st.caption(f'PDF第{page}页')
                st.write('默认文字摘录')
                st.code(str(item.get('original_excerpt', ''))[:1600], language='text')
                st.write('原生字形读取摘录')
                st.code(str(item.get('native_excerpt', ''))[:1600], language='text')
                url = str(report.get('source_url', ''))
                if type(page) is int and page > 0 and is_allowed_disclosure_url(url):
                    st.link_button(f'查看PDF文字读取原件第{page}页', url.split('#', 1)[0] + f'#page={page}')
    income_recoveries = result.get('income_layout_recoveries', report.get('income_layout_recoveries', []))
    for title, selected in (
        ('归母利润', [x for x in income_recoveries if isinstance(x, Mapping) and x.get('label') != '利润总额'] if isinstance(income_recoveries, list) else []),
        ('税前利润', [x for x in income_recoveries if isinstance(x, Mapping) and x.get('label') == '利润总额'] if isinstance(income_recoveries, list) else []),
    ):
        if not selected:
            continue
        with st.expander(f'查看{title}跨页读取依据'):
            for item in selected[:8]:
                if not isinstance(item, Mapping) or not isinstance(item.get('source_segments'), list):
                    continue
                st.write(str(item.get('note', '')))
                for segment in item['source_segments']:
                    if not isinstance(segment, Mapping):
                        continue
                    page = segment.get('page_number')
                    st.caption(f'PDF第{page}页原始文字')
                    st.code(str(segment.get('text', ''))[:2000], language='text')
                    url = str(report.get('source_url', ''))
                    if type(page) is int and page > 0 and is_allowed_disclosure_url(url):
                        st.link_button(f'查看{title}原件第{page}页', url.split('#', 1)[0] + f'#page={page}')
    balance_recoveries = result.get('balance_sheet_layout_recoveries', report.get('balance_sheet_layout_recoveries', []))
    if isinstance(balance_recoveries, list) and balance_recoveries:
        with st.expander('查看资产负债表页码读取依据'):
            st.write('仅识别连续报表页边界上的印刷页码；保留原始文字，未改写金额。PDF页码从文件首页起计，可能与印刷页码不同。')
            for item in balance_recoveries[:8]:
                if not isinstance(item, Mapping) or not isinstance(item.get('source_spans'), list):
                    continue
                for span in item['source_spans']:
                    if not isinstance(span, Mapping):
                        continue
                    page = span.get('page_number')
                    st.caption(f'PDF第{page}页原始文字')
                    st.code(str(span.get('original_text', ''))[:2000], language='text')
                    url = str(report.get('source_url', ''))
                    if type(page) is int and page > 0 and is_allowed_disclosure_url(url):
                        st.link_button(f'查看资产负债表原件第{page}页', url.split('#', 1)[0] + f'#page={page}')
    recoveries = result.get('cash_flow_layout_recoveries', report.get('cash_flow_layout_recoveries', []))
    if isinstance(recoveries, list) and recoveries:
        with st.expander(f'查看现金流换行与附注读取依据（{len(recoveries)}处）'):
            st.write('按完整科目、附注列和两期金额识别换行；保留原始文字与页码，没有改写原PDF或补入缺失金额。')
            for item in recoveries[:8]:
                if not isinstance(item, Mapping) or not isinstance(item.get('source_spans'), list):
                    continue
                st.write(str(item.get('label', '')))
                for span in item.get('source_spans', []):
                    if not isinstance(span, Mapping):
                        continue
                    page = span.get('page_number')
                    st.caption(f'PDF第{page}页原始文字')
                    st.code(str(span.get('original_text', ''))[:2000], language='text')
                    url = str(report.get('source_url', ''))
                    if type(page) is int and page > 0 and is_allowed_disclosure_url(url):
                        st.link_button(f'查看现金流原件第{page}页', url.split('#', 1)[0] + f'#page={page}')
    adjustments = result.get('pdf_text_adjustments', report.get('text_adjustments', []))
    if not isinstance(adjustments, list) or not adjustments:
        return
    with st.expander(f'查看负号换行处理依据（{len(adjustments)}处）'):
        st.write('仅连接同一表格单元格内的负号与金额；原PDF和原始文字没有修改。请结合原文复核，程序处理不等于人工确认。')
        for item in adjustments[:8]:
            if not isinstance(item, Mapping):
                continue
            page = item.get('page_number')
            st.caption(f"PDF第{page}页｜{item.get('label', '')}｜{item.get('column_year', '')}年列")
            original, derived = st.columns(2)
            original.write('原始文字')
            original.code(str(item.get('original_span', ''))[:1000], language='text')
            derived.write('程序读取')
            derived.code(str(item.get('replacement_span', ''))[:1000], language='text')
            st.caption(str(item.get('reason', ''))[:1000])
            url = str(report.get('source_url', ''))
            if type(page) is int and page > 0 and is_allowed_disclosure_url(url):
                st.link_button(f'打开第{page}页原文', url.split('#', 1)[0] + f'#page={page}')


def _show_income_reconciliation(result) -> None:
    """Show the checked profit relationships with source-unit differences."""
    from src.on_demand_financial_snapshot import income_reconciliation_rows, operating_reconciliation_rows
    _show_pdf_text_adjustments(result)
    statements = result.get('statement_reconciliation')
    if isinstance(statements, Mapping):
        extra_checks = [check for section in ('balance', 'cash') for check in statements.get(section, [])]
        if extra_checks:
            with st.expander('查看资产负债与现金流金额关系'):
                st.caption('按原报表单位逐项展示两期差额；核对范围见各条关系和利润表说明。自动检查不能替代人工复核。')
                rows = income_reconciliation_rows({'income_reconciliation': {'checks': extra_checks}})
                st.dataframe(rows, hide_index=True, width='stretch')
    detail = result.get('income_reconciliation')
    if not detail:
        template = result.get('statement_template', result.get('report', {}).get('statement_template', 'general'))
        if template == 'general':
            st.caption('此快照未保存利润表金额关系复核明细；重新生成后可查看。')
        return
    if detail.get('layout_recoveries'):
        with st.expander('查看利润表页码读取依据'):
            st.caption('仅识别连续报表页边界上的印刷页码；保留原始文字，未改写金额。')
            for item in detail['layout_recoveries'][:8]:
                for span in item.get('source_spans', []):
                    page = span.get('page_number')
                    st.caption(f'PDF第{page}页原始文字')
                    st.code(str(span.get('original_text', ''))[:2000], language='text')
                    url = str(result.get('report', result).get('source_url', ''))
                    if type(page) is int and page > 0 and is_allowed_disclosure_url(url):
                        st.link_button(f'查看利润表原件第{page}页', url.split('#', 1)[0] + f'#page={page}')
    if detail.get('signed_expense_presentation'):
        with st.expander('查看费用符号读取依据'):
            st.write(detail['signed_expense_presentation']['note'])
            for item in detail['signed_expense_presentation']['evidence']:
                st.caption(f"{item['label']}｜PDF第{_format_snapshot_pages(item['pages'])}页")
                st.code(str(item['excerpt']), language='text')
    with st.expander('查看利润表金额关系与差额', expanded=detail['status'] != 'passed'):
        st.write(detail['note'])
        if detail.get('text_derivation_note'):
            st.caption(detail['text_derivation_note'])
        st.caption(' '.join(str(detail.get(key, '')) for key in ('tax_presentation', 'rounding_note')))
        pages = detail.get('pages')
        st.caption(f"差额按报表原单位展示：{detail.get('unit') or '待核验'}｜PDF第{_format_snapshot_pages(pages)}页")
        rows = income_reconciliation_rows(result)
        if rows:
            st.dataframe(rows, hide_index=True, width='stretch')
        components = operating_reconciliation_rows(result)
        if components:
            st.write('营业收入至税前利润的原文分项')
            st.caption('按上方报表原单位展示。减项保留原文正负号；利息等明细已含在上级科目，不重复加总。')
            st.dataframe(components, hide_index=True, width='stretch')


def _show_onboarding_report_result(
    result: CandidateReportResult,
) -> None:
    """Show one compact extraction receipt without treating it as approval."""
    check_labels = {
        "income_statement_reconciled": "合并利润表",
        "balance_sheet_reconciled": "合并资产负债表",
        "cash_flow_statement_reconciled": "合并现金流量表",
    }
    check_columns = st.columns(3)
    for column, (key, label) in zip(
        check_columns,
        check_labels.items(),
        strict=True,
    ):
        if key == 'income_statement_reconciled' and result.get('statement_template', 'general') == 'general' and not result.get('income_reconciliation'):
            column.info(f'{label}：旧快照，需重算')
        elif result["statement_checks"][key]:
            column.success(f"{label}：通过")
        else:
            column.warning(f"{label}：待复核")

    _show_income_reconciliation(result)
    unit_check = result["unit_check"]
    if unit_check["passed"]:
        units = unit_check.get("units", [])
        st.caption(f"金额单位检查：通过｜{units[0] if units else '待核验'}")
    else:
        st.warning(str(unit_check["note"]))

    page_labels = {
        "income_statement": "利润表",
        "balance_sheet": "资产负债表",
        "cash_flow_statement": "现金流量表",
    }
    page_text = []
    for key, label in page_labels.items():
        page_range = result["statement_pages"].get(key)
        if page_range is None:
            page_text.append(f"{label}：未识别")
            continue
        start_page = page_range["start"]
        end_page = page_range["end"]
        pages = str(start_page) if start_page == end_page else (
            f"{start_page}–{end_page}"
        )
        page_text.append(f"{label}：PDF第{pages}页")
    st.caption("｜".join(page_text))

    value_labels = {
        "current_revenue": "营业收入",
        "current_net_profit": "归母/合并净利润",
        "current_operating_cash_flow": "经营现金流净额",
        "current_total_assets": "总资产",
        "current_total_liabilities": "总负债",
    }
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "财务年度": result["report_year"],
                    "指标": label,
                    "年报原始数值": result["values"].get(key),
                }
                for key, label in value_labels.items()
            ]
        ),
        hide_index=True,
        width="stretch",
    )
    st.caption(
        "PDF 指纹（SHA-256）："
        f"{result['evidence_fingerprint_sha256'][:16]}…｜"
        "用于识别本次证据文件，不是数字签名或第三方认证。"
    )


def render_company_onboarding_page() -> None:
    """Build a reviewable candidate package for one new audited company."""
    apply_product_theme()
    show_compact_page_header(
        "09 / 公司扩展 · ONBOARDING AGENT",
        "已核验公司扩展 Agent",
        "自动发现最近三份完整年报，逐份提取五项核心数据，并把页码、"
        "单位和跨年差异整理成人工复核候选包。",
    )
    st.info(
        "这项功能扩大的是“已核验深度案例层”，不是替代 Wind 的全市场数据库。"
        "系统不会未经人工确认就把候选数字写入正式目录。"
    )

    company = _selected_company()
    if company is None:
        st.markdown("### 选择候选公司")
        company = _render_company_search(
            key_prefix="audited_onboarding",
            navigate_on_success=False,
        )
    if company is None:
        st.caption("建议首个测试对象：美的集团（000333）。")
        show_product_footer()
        return

    _show_company_banner(company)
    if company["code"] in verified_financial_history_codes():
        st.warning(
            "该公司已经在已核验目录中。你仍可运行本流程检查最新报告，"
            "但结果只会作为更新候选包，不会覆盖现有数据。"
        )

    state_key = "audited_company_onboarding_state"
    notice_key = (
        "audited_company_onboarding_notice_"
        f"{company['canonical_code']}"
    )
    raw_state = st.session_state.get(state_key)
    if not isinstance(raw_state, dict) or (
        raw_state.get("canonical_code") != company["canonical_code"]
    ):
        raw_state = {
            "canonical_code": company["canonical_code"],
            "reports": [],
            "results": {},
        }
        st.session_state[state_key] = raw_state

    processing_notice = st.session_state.pop(notice_key, None)
    if isinstance(processing_notice, dict):
        notice_message = str(processing_notice.get("message", ""))
        if processing_notice.get("level") == "success":
            st.success(notice_message)
        else:
            st.warning(notice_message)

    st.markdown("### 第一步：建立三年年报候选任务")
    st.write(
        "Agent 只读取这家公司有限日期范围内的年报目录，排除摘要、半年报、"
        "问询和英文重复版本。此时不会下载 PDF。"
    )
    if st.button(
        "发现最近三份完整年报",
        type="primary",
        width="stretch",
        key=f"discover_onboarding_{company['canonical_code']}",
    ):
        end_date = date.today()
        start_date = end_date - timedelta(days=2_400)
        try:
            with st.spinner("正在读取官方年报目录……"):
                announcements = load_company_announcements(
                    company["code"],
                    start_date.isoformat(),
                    end_date.isoformat(),
                    "年报",
                )
                reports = select_recent_annual_reports(
                    announcements.to_dict("records")
                )
        except (DataSourceError, ValueError) as error:
            st.error(str(error))
        else:
            raw_state = {
                "canonical_code": company["canonical_code"],
                "reports": reports,
                "results": {},
            }
            st.session_state[state_key] = raw_state
            if len(reports) == 3:
                st.success("已建立最近三份完整年度报告的候选任务。")
            else:
                st.warning(
                    f"只找到 {len(reports)} 份可用完整年报；"
                    "候选包暂时不能通过连续三年检查。"
                )

    reports = raw_state.get("reports", [])
    results = raw_state.get("results", {})
    if not isinstance(reports, list) or not isinstance(results, dict):
        reports = []
        results = {}
    if not reports:
        st.caption(
            "先建立候选任务。公开目录暂不可用时，不会用搜索摘要或AI猜测补齐。"
        )
        show_product_footer()
        return

    typed_reports: list[AnnualReportCandidate] = reports
    typed_results: dict[str, CandidateReportResult] = results
    package = build_onboarding_package(
        company,
        typed_reports,
        typed_results,
    )
    processing = package["processing"]
    summary_columns = st.columns(4)
    summary_columns[0].metric("发现完整年报", f"{len(typed_reports)} / 3")
    summary_columns[1].metric(
        "已完成解析",
        f"{processing['processed_report_count']} / {len(typed_reports)}",
    )
    summary_columns[2].metric(
        "等待人工复核",
        str(processing["ready_for_human_review_count"]),
    )
    summary_columns[3].metric(
        "跨年差异线索",
        str(package["restatement_clue_count"]),
    )
    progress_value = (
        float(processing["processed_report_count"]) / len(typed_reports)
    )
    st.progress(
        progress_value,
        text="解析完成度只表示任务进度，不代表数据已经获准进入正式目录。",
    )

    st.markdown("### 第二步：逐份下载并核验")
    st.caption(
        "为保护 Render 免费服务器，每次只处理一份 PDF；解析完成后只保留"
        "五项数值、页码和文件指纹，不长期保存年报文件。"
    )
    report_options = {
        f"{report['report_year']}年｜{report['title']}": report
        for report in typed_reports
    }
    selected_label = st.selectbox(
        "选择本次核验的年度报告",
        options=list(report_options),
        key=f"onboarding_report_choice_{company['canonical_code']}",
    )
    selected_report = report_options[selected_label]
    process_columns = st.columns([1, 1])
    process_columns[0].link_button(
        "查看官方报告",
        selected_report["url"],
        width="stretch",
    )
    process_requested = process_columns[1].button(
        "下载并核验这一份年报",
        type="primary",
        width="stretch",
        key=(
            f"process_onboarding_{company['canonical_code']}_"
            f"{selected_report['report_year']}"
        ),
    )
    pending_reports = pending_annual_reports(typed_reports, typed_results)
    batch_requested = st.button(
        (
            "自动串行核验全部剩余报告"
            f"（{len(pending_reports)}份）"
        ),
        width="stretch",
        disabled=not pending_reports,
        key=f"process_all_onboarding_{company['canonical_code']}",
    )
    st.caption(
        "批量模式仍然一次只处理一份PDF；每份完成后立即释放原文件，"
        "同一浏览器会话内再次运行时会跳过已经成功的年度。"
    )
    if process_requested:
        try:
            with st.spinner(
                "正在临时下载PDF、核验三张报表并释放原始文件……"
            ):
                result = _process_onboarding_report(
                    company,
                    selected_report,
                )
        except (DataSourceError, ValueError) as error:
            st.error(str(error))
            st.info(
                "系统已停止本次接入。你可以打开官方报告确认它是否为扫描版、"
                "特殊行业报表，或文件是否超过免费服务器安全上限。"
            )
        else:
            typed_results[selected_report["url"]] = result
            raw_state["results"] = typed_results
            st.session_state[state_key] = raw_state
            if result["status"] == "ready_for_human_review":
                st.session_state[notice_key] = {
                    "level": "success",
                    "message": (
                        "三张报表和金额单位检查通过，已进入人工复核队列。"
                    ),
                }
            else:
                st.session_state[notice_key] = {
                    "level": "warning",
                    "message": (
                        "本报告存在未识别报表或单位问题，需要人工查看原文。"
                    ),
                }
            st.rerun()

    if batch_requested:
        batch_progress = st.progress(
            0.0,
            text="准备按年度逐份核验……",
        )
        failures: list[tuple[int, str]] = []
        completed_count = 0
        for index, report in enumerate(pending_reports, start=1):
            batch_progress.progress(
                (index - 1) / len(pending_reports),
                text=(
                    f"正在核验 {report['report_year']} 年报告｜"
                    f"第 {index} / {len(pending_reports)} 份"
                ),
            )
            try:
                result = _process_onboarding_report(company, report)
            except (DataSourceError, ValueError) as error:
                failures.append((report["report_year"], str(error)))
            else:
                typed_results[report["url"]] = result
                # Save each compact result before the next large PDF starts.
                raw_state["results"] = typed_results
                st.session_state[state_key] = raw_state
                completed_count += 1
            batch_progress.progress(
                index / len(pending_reports),
                text=f"已处理 {index} / {len(pending_reports)} 份",
            )

        raw_state["results"] = typed_results
        st.session_state[state_key] = raw_state
        if failures:
            failure_years = "、".join(
                f"{year}年" for year, _ in failures
            )
            st.session_state[notice_key] = {
                "level": "warning",
                "message": (
                    f"串行任务完成：成功 {completed_count} 份；"
                    f"{failure_years} 未通过，已保留给人工复核。"
                ),
            }
        else:
            st.session_state[notice_key] = {
                "level": "success",
                "message": (
                    f"已按顺序完成 {completed_count} 份年报核验；"
                    "全程一次只处理一份PDF。"
                ),
            }
        st.rerun()

    st.markdown("### 候选报告证据")
    for report in typed_reports:
        result = typed_results.get(report["url"])
        with st.container(border=True):
            title_column, link_column = st.columns([5, 1])
            title_column.markdown(
                f"#### {report['report_year']}年｜{report['title']}"
            )
            title_column.caption(
                f"公告日期：{report['published_date']}｜来源：巨潮资讯官方披露"
            )
            link_column.link_button(
                "原文 ↗",
                report["url"],
                width="stretch",
            )
            if result is None:
                st.info("等待逐份解析")
            else:
                _show_onboarding_report_result(result)

    package = build_onboarding_package(
        company,
        typed_reports,
        typed_results,
    )
    cross_checks = package["cross_report_checks"]
    if cross_checks:
        st.markdown("### 第三步：跨报告重述线索")
        changed_checks = [
            item
            for item in cross_checks
            if item["status"] == "changed_or_restated"
        ]
        if changed_checks:
            st.warning(
                "发现后续年报比较列与早期原始披露不一致。"
                "这可能是追溯调整或口径变化，不能直接当作错误。"
            )
        else:
            st.success("当前可比项目未发现跨报告数值变化。")
        metric_labels = {
            "revenue": "营业收入",
            "net_profit": "净利润",
            "operating_cash_flow": "经营现金流净额",
            "total_assets": "总资产",
            "total_liabilities": "总负债",
        }
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "财务年度": item["period_year"],
                        "指标": metric_labels[item["metric"]],
                        "首次披露": item["original_report_value"],
                        "后续比较列": item[
                            "later_report_comparative_value"
                        ],
                        "核验状态": {
                            "changed_or_restated": "存在差异，需查重述",
                            "unchanged": "一致",
                            "not_comparable": "单位或数据不可比",
                        }[item["status"]],
                    }
                    for item in cross_checks
                ]
            ),
            hide_index=True,
            width="stretch",
        )

    st.markdown("### 人工确认闸门")
    if package["status"] == "ready_for_human_review":
        st.success(
            "自动阶段完成：候选包可以交给人工逐项复核，但尚未进入正式目录。"
        )
    elif package["status"] == "human_review_required":
        st.warning("自动检查未全部通过，请先处理异常项。")
    elif package["status"] == "insufficient_report_history":
        st.warning("完整年报不足三份，暂不满足连续三年接入条件。")
    else:
        st.info("继续逐份解析，完成后再进入人工复核。")
    for action in package["approval_gate"]["required_actions"]:
        st.markdown(f"- {action}")

    st.download_button(
        "下载公司接入候选包（JSON）",
        data=serialise_onboarding_package(package),
        file_name=(
            f"{company['code']}_{company['name']}_audited_candidate.json"
        ),
        mime="application/json",
        width="stretch",
    )
    st.caption(
        "候选包明确记录 catalogue_written=false；下载不会自动修改网站数据库。"
    )
    if package["status"] == "ready_for_human_review":
        st.markdown("### 第四步：生成标准数据草稿")
        st.warning(
            "CSV 已按人民币元统一换算，但 verification_status 保持为 candidate。"
            "正式数据加载器会拒绝它，直至人工完成复核并明确批准。"
        )
        try:
            financial_history_draft = serialise_financial_history_draft(
                package
            )
        except ValueError as error:
            st.warning(str(error))
        else:
            st.download_button(
                "下载标准财务历史CSV草稿",
                data=financial_history_draft,
                file_name=(
                    f"{company['code']}_{company['name']}"
                    "_financial_history_candidate.csv"
                ),
                mime="text/csv",
                width="stretch",
            )
            st.caption(
                "该文件只减少手工整理工作，不代表公司已经进入已核验目录。"
            )
    show_product_footer()


def _format_snapshot_amount(value: object) -> str:
    """Format a normalised RMB amount without implying false precision."""
    if value is None:
        return "待核验"
    return f"¥{float(value) / 100_000_000:,.2f}亿"


def _format_snapshot_ratio(value: object) -> str:
    """Format one deterministic ratio or retain its evidence gap."""
    if value is None:
        return "待核验"
    return f"{float(value):.1%}"


def _format_snapshot_pages(pages: object) -> str:
    """Format an inclusive PDF page range from compact provenance."""
    if not isinstance(pages, Mapping):
        return "待核验"
    start = int(pages["start"])
    end = int(pages["end"])
    return str(start) if start == end else f"{start}–{end}"


def _snapshot_metric_source(metric: Mapping[str, object]) -> Mapping[str, object]:
    """Return explicit provenance, including a safe legacy fallback."""
    raw_source = metric.get("source")
    if isinstance(raw_source, Mapping):
        return raw_source
    return {
        "raw_current_value": None,
        "raw_previous_value": None,
        "original_unit": "",
        "accounting_basis": "旧快照未保存原始口径，需重新生成",
        "comparison_basis": "旧快照未保存比较口径",
        "statement": str(metric.get("statement", "")),
        "pages": metric.get("pages"),
        "excerpt": "",
        "excerpt_status": "unavailable_legacy",
    }


def _format_snapshot_original_value(value: object, unit: object) -> str:
    if value is None:
        return "原值未保存"
    return f"{float(value):,.2f} {str(unit).strip()}".strip()


def _financial_snapshot_review_for(
    snapshot: Mapping[str, object],
) -> dict[str, object]:
    """Reuse only the review that belongs to this exact source PDF."""
    stored = st.session_state.get(FINANCIAL_SNAPSHOT_REVIEW_SESSION_KEY)
    if isinstance(stored, Mapping):
        try:
            validate_financial_snapshot_review(stored)
        except FinancialSnapshotReviewError:
            stored = None
        else:
            same_source = stored.get("source_fingerprint_sha256") == snapshot.get(
                "source_fingerprint_sha256"
            )
            stored_company = stored.get("company")
            snapshot_company = snapshot.get("company")
            same_company = (
                isinstance(stored_company, Mapping)
                and isinstance(snapshot_company, Mapping)
                and stored_company.get("canonical_code")
                == snapshot_company.get("canonical_code")
            )
            if same_source and same_company:
                return dict(stored)

    review = build_financial_snapshot_review(snapshot)
    st.session_state[FINANCIAL_SNAPSHOT_REVIEW_SESSION_KEY] = review
    return review


def _render_official_restatement_explanation(row: Mapping[str, object], comparison: Mapping[str, object]) -> None:
    """Render the explanation stored in this receipt, without lookup or fetch."""
    if "official_restatement_evidence" not in row:
        return
    evidence = validated_stored_restatement_evidence(comparison, row)
    if evidence is None:
        st.caption("重述说明与此对照记录不一致或字段不完整，待重新核对；未据此解释差异。")
        return
    report = evidence.get("subsequent_report")
    if (row.get("status") != "amount_difference"
            or evidence.get("effect") != "explanation_only"
            or not isinstance(report, Mapping)):
        return
    url = str(report.get("source_url", ""))
    if not is_allowed_disclosure_url(url):
        st.caption("已保存的差异说明缺少可信官方链接，请重新核对来源。")
        return
    st.markdown(f"**{row.get('label', '金额差异')}：已有对应的官方重述说明**")
    st.write(evidence.get("explanation", ""))
    def page_text(value):
        return "、".join(str(p) for p in value if type(p) is int and p > 0) if isinstance(value, list) else "未记录"
    if evidence.get("evidence_basis") == "annual_original_to_subsequent_restated":
        annual = evidence["annual_report"]
        st.write(
            f"同一 {evidence['period_end']} 的金额："
            f"{evidence['report_year']} 年报原列值 {annual['amount_value']}（{annual['amount_unit']}，"
            f"PDF 第 {page_text(annual['amount_pages'])} 页）→ "
            f"后续报告重述比较值 {report['after_value']}（{report['amount_unit']}，"
            f"PDF 第 {page_text(report['amount_pages'])} 页）。"
            "本次公开值与重述比较值相同，原年报候选保留原值。"
        )
        st.caption("本条选用的后续金额页未并列调整前值；原值来自原年报。")
        st.link_button(f"查看原年报金额出处 · {row.get('label', '金额差异')}",
            annual['source_url'] + f"#page={annual['amount_pages'][0]}")
    else:
        st.write(
            f"同一 {evidence.get('period_end', '期末')} 的金额："
            f"调整前 {report.get('before_value', '未记录')} → "
            f"调整后 {report.get('after_value', '未记录')}（{report.get('amount_unit', '单位待核对')}）。"
            "本次公开值与调整后金额相同，原年报候选保留原值。"
        )
    st.caption(
        f"后续披露：{report.get('title', '官方报告')}｜公告日期：{report.get('published_date', '未记录')}｜"
        f"金额见 PDF 第 {page_text(report.get('amount_pages'))} 页；"
        f"原因见第 {page_text(report.get('explanation_pages'))} 页。页码从 PDF 首页起计。"
    )
    st.link_button(f"查看官方重述出处 · {row.get('label', '金额差异')}", url)
    limitations = evidence.get("limitations", "")
    st.caption("；".join(str(x) for x in limitations) if isinstance(limitations, list) else str(limitations))
    st.caption("这是一条差异解释线索，未完成人工复核，也未确认公开数据商的更新过程。")


def _render_comparison_input_provenance(comparison: Mapping[str, object]) -> None:
    """Describe the recorded input route without authenticating imported data."""
    labels = {
        "user_uploaded_official_report_candidate": "用户上传的年报候选",
        "redownloaded_exact_tested_official_report": "重新读取已测试的官方原件",
    }
    value = comparison.get("annual_input_provenance")
    label = labels.get(value, "此记录未保存输入方式") if isinstance(value, str) else "此记录未保存输入方式"
    st.caption(f"记录的年报输入方式：{label}。输入方式不代表已完成人工复核。")


def _render_public_financial_reconciliation(snapshot: Mapping[str, object]) -> None:
    """Offer source comparison without changing any human review decisions."""
    company = snapshot["company"]
    _render_public_financial_save_notice(company)
    with st.expander("对照公开源与年报数字 · 查找需要复核的差异", expanded=False):
        history = _matching_public_financial_history(company)
        if history is None:
            st.caption("当前没有同公司的当日公开财务数据；点击后取数，已有年报快照不会重新下载。")
            if st.button("获取公开财务并对照此年报", key="snapshot_public_compare_fetch", width="stretch"):
                try:
                    history = load_public_financial_history(company["code"], company["name"], _utc_today().isoformat())
                    _remember_public_financial_history(history)
                except (DataSourceError, ValueError) as error:
                    st.error(str(error))
            if history is None:
                return
        try:
            result = build_public_financial_reconciliation(history, snapshot)
        except (ValueError, TypeError, KeyError) as error:
            st.warning(f"暂不能对照：{error}")
            return
        st.caption(f"只对照 {result['report_year']} 年本期列｜公开源更新：{result['public_updated_date']}｜年报公告：{result['annual_published_date']}")
        _render_comparison_input_provenance(result)
        st.warning(result["limitation"])
        labels = {"amount_close": "金额接近，口径待核验", "amount_difference": "金额有差异，需追查", "not_comparable": "数据不足，暂不可比"}
        st.dataframe(pd.DataFrame([{
            "指标": row["label"], "公开源（元）": row["public_yuan"],
            "年报提取候选（元）": row["annual_candidate_yuan"],
            "年报候选减公开值（元）": row["difference_yuan"], "状态": labels[row["status"]],
            "PDF页码": _format_snapshot_pages(row["pages"]),
        } for row in result["rows"]]), hide_index=True, width="stretch")
        st.caption(result["tolerance_rule"])
        st.link_button("公开源", result["public_source_url"])
        st.link_button("官方年报", result["annual_source_url"])
        for row in result["rows"]:
            st.markdown(f"**{row['label']}：复核重点**")
            st.write("；".join(row["verification_tasks"]))
            _render_official_restatement_explanation(row, result)
        st.info("请在下方逐项确认、修改或驳回年报数字。对照结果不会替你作出复核决定，也不会覆盖公开数据。")
        if st.button("将两源对照保存到研究案件", key="snapshot_comparison_save", width="stretch", disabled=not _research_case_write_ready()):
            try:
                artifact_id = _write_public_reconciliation_to_research_case(company, history, snapshot)
            except (ValueError, KeyError, TypeError) as error:
                st.error(f"保存对照失败：{error}")
            else:
                st.session_state["_wfz_public_financial_save_notice"] = {"code": company["canonical_code"], "artifact_id": artifact_id}
                st.rerun()

        st.download_button("下载两源金额对照与复核清单（JSON）", json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False),
            file_name=f"{company['code']}_{result['report_year']}_source_comparison.json", mime="application/json", key="snapshot_public_compare_download")


def _render_financial_snapshot_review(
    snapshot: Mapping[str, object],
) -> dict[str, object]:
    """Require an explicit decision on every extracted core number."""
    review = _financial_snapshot_review_for(snapshot)
    status_labels = {
        "pending": "待复核",
        "confirmed": "已确认原值",
        "corrected": "已人工修改",
        "rejected": "已驳回",
    }
    choice_to_action = {
        "确认原值": "confirm",
        "修改数值": "correct",
        "驳回该项": "reject",
    }
    decision_to_choice = {
        "confirmed": "确认原值",
        "corrected": "修改数值",
        "rejected": "驳回该项",
    }

    st.subheader("年报数字人工复核闭环")
    st.write(
        "自动提取不是人工核验。请逐项查看原值、原单位、合并口径、"
        "PDF页码和原文摘录，再明确确认、修改或驳回。"
    )
    decided_count = sum(
        metric["decision"] != "pending" for metric in review["metrics"]
    )
    st.progress(decided_count / len(review["metrics"]))
    st.caption(f"已完成 {decided_count} / {len(review['metrics'])} 项复核。")

    for metric in review["metrics"]:
        source = metric["source"]
        metric_key = str(metric["key"])
        control_prefix = f"snapshot_review_{review['review_id']}_{metric_key}"
        with st.container(border=True):
            heading_columns = st.columns([4, 1])
            heading_columns[0].markdown(f"#### {metric['label']}")
            heading_columns[1].caption(status_labels[str(metric["decision"])])
            value_columns = st.columns(3)
            value_columns[0].caption("年报原值 / 原单位")
            # Full source amounts are review evidence; metric cards truncate long values.
            value_columns[0].write(
                _format_snapshot_original_value(
                    source.get("raw_current_value"),
                    source.get("original_unit"),
                ),
            )
            value_columns[0].caption(
                "比较栏原值："
                + _format_snapshot_original_value(
                    source.get("raw_previous_value"), source.get("original_unit")
                )
            )
            value_columns[1].metric(
                "程序换算值",
                _format_snapshot_amount(metric["original_value_yuan"]),
            )
            value_columns[2].metric(
                "证据页码",
                _format_snapshot_pages(source.get("pages")),
            )
            st.caption(
                f"{source.get('accounting_basis', '口径待核验')}｜"
                f"{source.get('statement', '')}｜"
                f"比较口径：{source.get('comparison_basis', '待核验')}"
            )
            excerpt = str(source.get("excerpt", "")).strip()
            if excerpt:
                st.markdown("**对应原文短摘录**")
                st.write(excerpt)
            else:
                st.warning(
                    "本项未保存对应原文摘录。请查看官方年报原文，"
                    "定位相应报表项目后再复核。"
                )

            existing_choice = decision_to_choice.get(str(metric["decision"]))
            choice = st.radio(
                "本项人工决策",
                options=list(choice_to_action),
                index=(
                    list(choice_to_action).index(existing_choice)
                    if existing_choice in choice_to_action
                    else None
                ),
                horizontal=True,
                key=f"{control_prefix}_choice",
            )
            corrected_value = None
            reason = ""
            if choice == "修改数值":
                proposed = metric.get("corrected_value_yuan")
                if proposed is None:
                    proposed = metric.get("original_value_yuan") or 0.0
                corrected_value = st.number_input(
                    "人工修改值（人民币元）",
                    value=float(proposed),
                    step=1.0,
                    format="%.2f",
                    key=f"{control_prefix}_corrected_value",
                )
                reason = st.text_area(
                    "修改理由（必填，建议写明核对页码与口径）",
                    value=str(metric.get("reason", "")),
                    max_chars=240,
                    key=f"{control_prefix}_correction_reason",
                )
            elif choice == "驳回该项":
                reason = st.text_area(
                    "驳回理由（必填）",
                    value=str(metric.get("reason", "")),
                    max_chars=240,
                    key=f"{control_prefix}_rejection_reason",
                )

            if st.button(
                "保存本项复核决定",
                width="stretch",
                key=f"{control_prefix}_save",
            ):
                if choice is None:
                    st.warning("请先选择确认、修改或驳回。")
                else:
                    try:
                        action = choice_to_action[choice]
                        if action == "confirm":
                            updated = confirm_snapshot_metric(review, metric_key)
                        elif action == "correct":
                            updated = correct_snapshot_metric(
                                review,
                                metric_key,
                                float(corrected_value),
                                reason,
                            )
                        else:
                            updated = reject_snapshot_metric(
                                review,
                                metric_key,
                                reason,
                            )
                    except FinancialSnapshotReviewError as error:
                        st.error(str(error))
                    else:
                        st.session_state[
                            FINANCIAL_SNAPSHOT_REVIEW_SESSION_KEY
                        ] = updated
                        st.rerun()
    return review


def _financial_review_is_in_research_case(
    company: CompanyIdentity,
    review_id: object,
) -> bool:
    """Detect the deterministic review artifact and prevent duplicate writes."""
    if not isinstance(review_id, str) or not review_id:
        return False
    store = _research_case_store_snapshot()
    cases = store.get("cases", {})
    if not isinstance(cases, Mapping):
        return False
    for case in cases.values():
        if not isinstance(case, Mapping):
            continue
        if case.get("lifecycle") != "active":
            continue
        if case.get("scope", {}).get("mode") != "current":
            continue
        if (
            case.get("company", {}).get("canonical_code")
            != company["canonical_code"]
        ):
            continue
        for artifact in case.get("artifacts", []):
            if not isinstance(artifact, Mapping):
                continue
            payload = artifact.get("payload", {})
            review = payload.get("review", {}) if isinstance(payload, Mapping) else {}
            if (
                artifact.get("module") == "financial_snapshot"
                and isinstance(review, Mapping)
                and review.get("review_id") == review_id
            ):
                return True
    return False


def _write_financial_review_to_research_case(
    company: CompanyIdentity,
    workpaper: Mapping[str, object],
) -> None:
    """Write only a completed five-metric human review into the current case."""
    if not _research_case_write_ready():
        st.session_state["_wfz_financial_case_writeback_error"] = (
            "本机案件档案尚未完成读取或上一项更新仍在保存；"
            "为防止覆盖进度，本次没有写入。"
        )
        return

    original_store = _research_case_store_snapshot()
    try:
        working_store, case = _ensure_company_research_case(
            original_store,
            company,
        )
        emitted_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        patch = build_financial_review_research_case_patch(
            case,
            workpaper,
            patch_id=(
                f"financial-review:{company['canonical_code']}:"
                f"{uuid4().hex}"
            ),
            emitted_at=emitted_at,
        )
        updated_store = _reduce_research_case_command(
            working_store,
            "apply_patch",
            patch=patch,
        )
        _stage_research_case_store(
            updated_store,
            base_store_revision=int(original_store["store_revision"]),
        )
    except (
        KeyError,
        TypeError,
        ValueError,
        FinancialSnapshotReviewError,
        ResearchCaseCapacityError,
        ResearchCaseConflictError,
        ResearchCaseValidationError,
    ) as error:
        st.session_state["_wfz_financial_case_writeback_error"] = str(error)
        return

    st.session_state["_wfz_financial_case_writeback_notice"] = (
        "年报五项人工复核结果已写入这家公司的同一份研究案件。"
        "已确认或更正的数字成为可追溯证据；被驳回的数字仍是未知项，"
        "不会进入有效比率或结论。"
    )


def _render_tested_snapshot_input(company) -> None:
    """Offer an explicit exact-version source when discovery is unavailable."""
    from src.tested_report_snapshot import tested_report_options, load_tested_report_snapshot
    try:
        rows = tested_report_options(company)
    except ValueError:
        return
    if not rows:
        return
    with st.expander("从已测试的官方原件生成"):
        st.caption("选择报告年度和版本后，重新下载原件并检查金额。这里不保证是最新披露，历史测试不能代替本次检查或人工复核。")
        by_hash = {r['source_sha256']: r for r in rows}
        def source_label(fingerprint):
            row = by_hash[fingerprint]
            status = '此前通过自动检查' if row['status'] == 'ready_for_human_review' else '此前仍有缺口'
            return f"{row['report_year']}年度｜披露 {row['published_date']}｜{row['page_count']}页｜{status}｜版本 {fingerprint[:8]}"
        chosen = st.selectbox("选择已测试年报版本", list(by_hash), format_func=source_label,
            key=f"tested_snapshot_source_{company['canonical_code']}")
        row = by_hash[chosen]
        st.link_button("查看这份官方原件", row['source_url'])
        if row['status'] != 'ready_for_human_review':
            st.info("这份原件此前未通过自动检查，重新读取仍可能保留缺口。")
        if not st.button("读取这份官方年报", key=f"read_tested_snapshot_{company['canonical_code']}", width="stretch"):
            return
        st.session_state.pop("on_demand_financial_snapshot", None)
        st.session_state.pop(FINANCIAL_SNAPSHOT_REVIEW_SESSION_KEY, None)
        try:
            with st.spinner("正在下载所选官方原件、核对文件版本并重新检查金额……"):
                snapshot = load_tested_report_snapshot(company, chosen)
            st.session_state["on_demand_financial_snapshot"] = snapshot
            st.success("已读取所选原件；检查结果和待复核金额见下方。")
        except (DataSourceError, ValueError, TypeError, KeyError) as error:
            st.error(str(error))
            st.info("可以打开上方官方原件链接，或通过下方入口手工上传核验。")
        except MemoryError:
            st.error("报告解析超过当前内存范围，已停止；请查看官方原文。")
        finally:
            gc.collect()


def _render_manual_snapshot_input(company) -> None:
    """Provide a bounded explicit fallback when the official index is unavailable."""
    code = company["canonical_code"]
    with st.expander("官方接口不可用？手工上传公开年报继续核验"):
        st.caption("上传中文完整年报（最多32 MB），填写对应官方原文链接和公告日期。不会自动认定文件与链接一致；请勿上传个人或机密资料。")
        with st.form(f"manual_snapshot_form_{code}"):
            uploaded = st.file_uploader("公开完整年度报告PDF", type=["pdf"], key=f"manual_snapshot_file_{code}")
            year = st.number_input("报告财务年度", min_value=1990, max_value=_utc_today().year - 1, value=_utc_today().year - 1, step=1, key=f"manual_snapshot_year_{code}")
            source = st.text_input("对应的官方原文链接", placeholder="https://static.cninfo.com.cn/.../report.PDF", key=f"manual_snapshot_url_{code}")
            published = st.date_input("真实公告日期", value=None, max_value=_utc_today(), key=f"manual_snapshot_date_{code}")
            confirmed = st.checkbox(f"我已核对：上传文件、官方链接及年度都属于 {company['name']}（{code}）", key=f"manual_snapshot_confirm_{code}")
            submitted = st.form_submit_button("用上传年报生成候选快照", width="stretch")
        if not submitted:
            return
        st.session_state.pop("on_demand_financial_snapshot", None)
        st.session_state.pop(FINANCIAL_SNAPSHOT_REVIEW_SESSION_KEY, None)
        pdf_bytes = None
        try:
            if uploaded is None:
                raise ValueError("请先选择完整年度报告PDF。")
            # A writable getbuffer() view copies Streamlit's shared upload
            # bytes. The public size field permits a check without that copy;
            # verify the actual bytes again before parsing.
            if type(uploaded.size) is not int or uploaded.size < 0:
                raise ValueError("无法确认上传PDF的文件大小，请重新选择文件。")
            if uploaded.size > MANUAL_PDF_MAX_BYTES:
                raise ValueError("手工上传PDF超过32 MB上限。")
            pdf_bytes = uploaded.getvalue()
            if not isinstance(pdf_bytes, bytes):
                raise ValueError("无法读取上传PDF，请重新选择文件。")
            if len(pdf_bytes) > MANUAL_PDF_MAX_BYTES:
                raise ValueError("手工上传PDF超过32 MB上限。")
            with st.spinner("正在校验报告身份、年度及三张报表……"):
                snapshot = build_manual_financial_snapshot(company, pdf_bytes, report_year=int(year),
                    source_url=source, published_date=published, identity_confirmed=confirmed)
            st.session_state["on_demand_financial_snapshot"] = snapshot
            st.success("已生成手工年报候选；请继续查看两源对照并逐项人工复核。")
        except (ValueError, TypeError, KeyError) as error:
            st.error(str(error))
        except MemoryError:
            st.error("报告解析超过当前内存范围，已停止；请查看官方原文。")
        finally:
            pdf_bytes = None
            gc.collect()


def _show_annual_report_coverage(company=None):
    """Show tested source versions without fetching or approving any report."""
    from src.annual_report_coverage import (
        load_coverage_catalog, coverage_summary, reports_for_company,
        sample_company_identity, STATUSES,
    )
    try:
        catalog = load_coverage_catalog()
        summary = coverage_summary(catalog)
        selected = reports_for_company(catalog, company) if company is not None else catalog['reports']
    except ValueError:
        st.caption('完整年报测试范围暂时无法读取；本次报告仍须独立检查。')
        return company
    with st.expander('查看已测试的年报范围', key='annual_report_coverage_panel', on_change='rerun'):
        st.write(f"已测试 {summary['companies']} 家公司、{summary['report_versions']} 份完整年报原件；"
                 f"{summary['candidates']} 份通过自动检查，{summary['needs_review']} 份仍有缺口。")
        st.caption('能搜索到股票，不代表其年报已通过测试；自动检查通过也不代表完成人工复核。'
                   '以下结果只对应列出的原件版本，其他年度或版本仍需重新检查。同一年度可能有不同披露版本。')
        st.caption('测试记录时间：' + catalog['tested_at'].replace('T', ' ').replace('+00:00', ' UTC'))
        if company is not None:
            if st.checkbox('查看全部测试样本', key='annual_report_coverage_all'):
                selected = catalog['reports']
            elif not selected:
                st.info('尚无这家公司的完整年报测试记录。可以继续尝试按需解析，但结果须由本次原件检查决定。')
        if selected:
            rows = [{'公司': r['company_name'], '股票代码': r['canonical_code'], '报告年度': r['report_year'],
                     '处理结果': STATUSES[r['status']], '完整页数': r['page_count'], '公告日期': r['published_date'],
                     '说明': r['reason'], '官方原件': r['source_url']} for r in selected]
            st.dataframe(pd.DataFrame(rows), hide_index=True, width='stretch',
                column_config={'报告年度': st.column_config.NumberColumn(format='%d'),
                               '官方原件': st.column_config.LinkColumn(display_text='打开官方原件')})
        st.caption('这份范围记录不会跳过当前报告的解析、金额检查或逐项人工复核，也不是全市场覆盖率。')
    if company is not None:
        resolved = sample_company_identity(company, catalog)
        if resolved['name'] != company['name']:
            st.caption(f"公司名称“{resolved['name']}”来自已测试的历史年报记录；本次上传仍须核对公司身份。")
        return resolved
    return None


def render_financial_snapshot_page() -> None:
    """Generate one temporary, page-linked snapshot for an A-share company."""
    apply_product_theme()
    _sync_research_case_store()
    show_compact_page_header(
        "财务 / 按需快照 · ON-DEMAND FINANCIAL SNAPSHOT",
        "A股按需财务快照 Agent",
        "输入或选择A股公司后，可查找最新年报或选择已测试官方原件，"
        "完成三表勾稽、金额单位校验和核心指标计算；按需处理报告，"
        "不预先囤积全市场PDF。",
    )
    _render_research_case_storage_notice()
    case_write_error = st.session_state.pop(
        "_wfz_financial_case_writeback_error",
        None,
    )
    if isinstance(case_write_error, str) and case_write_error:
        st.error(f"写入研究案件失败：{case_write_error}")
    case_write_notice = st.session_state.pop(
        "_wfz_financial_case_writeback_notice",
        None,
    )
    if isinstance(case_write_notice, str) and case_write_notice:
        st.success(case_write_notice)
        if st.button(
            "返回研究案件查看更新",
            width="stretch",
            key="financial_review_return_to_case",
        ):
            _switch_page("workspace")
    company = _selected_company()
    company = _show_annual_report_coverage(company)
    if company is None:
        st.warning("请先输入要生成财务快照的A股公司名称或6位代码。")
        company = _render_company_search(
            key_prefix="financial_snapshot",
            navigate_on_success=False,
        )
        if company is not None:
            # Remove the search form before creating upload widgets. Otherwise
            # its disappearance on the next submit changes their layout IDs.
            st.rerun()
    if company is None:
        show_product_footer()
        return

    _show_company_banner(company)
    with st.container(border=True):
        st.markdown("#### 一次请求，完成五步资料整理")
        st.write(
            "核验公司身份 → 查找最新完整年报 → 临时下载PDF → "
            "勾稽三张报表 → 输出带原文页码的候选快照。"
        )
        st.caption(
            "只有点击按钮后才访问公开数据源。PDF不会写入项目仓库或"
            "服务器数据库；候选结果保留在当前会话，仍须逐项人工复核。"
        )
        generate_requested = st.button(
            "生成最新年报财务快照",
            type="primary",
            width="stretch",
            key=f"generate_financial_snapshot_{company['canonical_code']}",
        )

    if generate_requested:
        st.session_state.pop("on_demand_financial_snapshot", None)
        st.session_state.pop(FINANCIAL_SNAPSHOT_REVIEW_SESSION_KEY, None)
        pdf_bytes: bytes | None = None
        extracted_pages: list[ExtractedPage] | None = None
        try:
            with st.spinner("正在定位最新完整年度报告……"):
                end_date = date.today()
                start_date = end_date - timedelta(days=550)
                announcements = load_company_announcements(
                    company["code"],
                    start_date.isoformat(),
                    end_date.isoformat(),
                    "年报",
                )
                latest_report = select_latest_annual_report(announcements)
                if latest_report is None:
                    raise ValueError(
                        "最近550天内没有找到可自动载入的完整年度报告。"
                    )
                report_candidates = select_recent_annual_reports(
                    [latest_report.to_dict()],
                    limit=1,
                )
                if not report_candidates:
                    raise ValueError(
                        "最新公告的报告期或官方来源未通过自动校验。"
                    )
                report = report_candidates[0]

            with st.spinner("正在临时下载年报并勾稽三张报表……"):
                # Keep the free service stable: this focused workflow does not
                # retain the PDF in a Streamlit cache and rejects oversized
                # source files before parsing them.
                pdf_bytes = download_official_pdf(
                    report["url"],
                    max_bytes=SNAPSHOT_PDF_MAX_BYTES,
                )
                extracted_pages = extract_pdf_pages(
                    pdf_bytes,
                    max_bytes=SNAPSHOT_PDF_MAX_BYTES,
                    include_financial_geometry=True,
                    financial_report_year=report['report_year'],
                )
                candidate_result = build_candidate_report_result(
                    company,
                    report,
                    pdf_bytes,
                    extracted_pages,
                )
                snapshot = build_on_demand_financial_snapshot(
                    company,
                    candidate_result,
                )
                st.session_state["on_demand_financial_snapshot"] = snapshot
        except (DataSourceError, ValueError) as error:
            st.error(str(error))
            st.info(
                "系统没有猜测缺失数值。你仍可进入“年报与证据”页面，"
                "通过官方链接下载后手工上传分析。"
            )
        except MemoryError:
            st.error(
                "该报告解析所需内存超过当前免费服务器的安全范围，"
                "系统已停止本次任务。"
            )
        finally:
            # Drop all request-local references.  The retained session object
            # contains only metrics, checks, page ranges and source metadata.
            extracted_pages = None
            pdf_bytes = None
            gc.collect()

    _render_tested_snapshot_input(company)
    _render_manual_snapshot_input(company)

    stored_snapshot = st.session_state.get("on_demand_financial_snapshot")
    snapshot: OnDemandFinancialSnapshot | None = None
    if (
        isinstance(stored_snapshot, dict)
        and isinstance(stored_snapshot.get("company"), dict)
        and stored_snapshot["company"].get("canonical_code")
        == company["canonical_code"]
    ):
        snapshot = stored_snapshot  # type: ignore[assignment]

    if snapshot is None:
        st.info(
            "尚未生成当前公司的快照。本功能面向普通A股年度报告；"
            "银行、保险、扫描版或特殊报表版式可能需要人工分析。"
        )
        st.warning(
            "自动提取结果只是候选数据，不是审计意见、估值结论或买卖建议。"
        )
        show_product_footer()
        return

    legacy_income_check = snapshot['report'].get('statement_template', 'general') == 'general' and not snapshot.get('income_reconciliation')
    if legacy_income_check:
        st.info('旧版候选快照；利润表金额关系需重新生成核对。')
    elif snapshot["status"] == "ready_for_human_review":
        st.success(snapshot["status_label"])
    else:
        st.warning(snapshot["status_label"])

    report = snapshot["report"]
    with st.container(border=True):
        st.markdown("#### 官方来源与处理状态")
        st.write(str(report["title"]))
        st.caption(
            f"报告期：{report['report_year']}｜公告日："
            f"{report['published_date']}｜PDF共 {report['page_count']} 页。"
        )
        st.link_button(
            "查看官方年报原文",
            str(report["source_url"]),
            width="stretch",
        )
        st.caption(snapshot["unit_note"])
        if snapshot.get('extraction_note'):
            st.warning(snapshot['extraction_note'])

    st.subheader("三张报表自动勾稽")
    statement_labels = {
        "income_statement_reconciled": "利润表",
        "balance_sheet_reconciled": "资产负债表",
        "cash_flow_statement_reconciled": "现金流量表",
    }
    statement_columns = st.columns(3)
    for column, (key, label) in zip(
        statement_columns,
        statement_labels.items(),
    ):
        passed = snapshot["statement_checks"].get(key, False)
        column.metric(label, '旧快照，需重算' if legacy_income_check and key == 'income_statement_reconciled' else "通过" if passed else "待人工检查")

    _show_income_reconciliation(snapshot)
    st.subheader("核心财务快照")
    metric_columns = st.columns(3)
    for index, metric in enumerate(snapshot["metrics"]):
        delta = (
            None
            if metric["change_rate"] is None
            else f"同比/较上年末 {metric['change_rate']:+.1%}"
        )
        metric_columns[index % 3].metric(
            metric["label"],
            _format_snapshot_amount(metric["current_yuan"]),
            delta=delta,
            delta_color="off",
            help=(
                f"来源：{metric['statement']} PDF第"
                f"{_format_snapshot_pages(metric['pages'])}页。"
            ),
        )

    st.caption(
        "变化率使用本次年报内的比较栏计算；利润表和现金流量表是同比，"
        "资产负债表是较上年末。比较栏可能包含追溯调整。"
    )
    for metric in snapshot["metrics"]:
        if metric.get("change_rate_note"):
            st.caption(f"{metric['label']}：{metric['change_rate_note']}")
    st.subheader("确定性比例")
    from src.financial_sector_policy import is_special_financial_template
    bank_template = is_special_financial_template(snapshot['report'].get('statement_template'))
    if bank_template:
        st.info("金融机构报表使用专用处理规则；下列普通公司比例不适用，已停算。未通过自动检查的金额不会展示；行业监管指标需要另行核验。")
    ratio_columns = st.columns(3)
    for column, label, key in zip(ratio_columns,
        ("净利率（同一提取口径）", "经营现金流 / 净利润", "资产负债率"),
        ("net_profit_margin", "operating_cash_conversion", "liabilities_to_assets")):
        column.metric(label, "不适用" if bank_template else _format_snapshot_ratio(snapshot["ratios"][key]))
    if not bank_template:
        st.caption(
            "公式：净利率 = 净利润 ÷ 营业收入；现金利润比 = 经营活动现金流量"
            "净额 ÷ 净利润；资产负债率 = 负债总额 ÷ 资产总额。"
        )
        st.caption(
            "比例仅在分母为正且金额可用时计算；净利润为零或亏损时不展示现金利润比。"
            "数值缺失或三表未全部通过时也不计算，不会用0代替缺失值。"
        )

    with st.expander("查看证据页码、文件指纹与使用边界"):
        for metric in snapshot["metrics"]:
            source = _snapshot_metric_source(metric)
            st.write(
                f"- {metric['label']}：本期 "
                f"{_format_snapshot_amount(metric['current_yuan'])}｜比较栏 "
                f"{_format_snapshot_amount(metric['previous_yuan'])}｜"
                f"{metric['statement']} PDF第"
                f"{_format_snapshot_pages(metric['pages'])}页"
            )
            st.caption(
                "年报原值："
                f"{_format_snapshot_original_value(source.get('raw_current_value'), source.get('original_unit'))}｜"
                f"{source.get('accounting_basis', '口径待核验')}"
            )
            st.caption(
                "比较栏原值："
                + _format_snapshot_original_value(
                    source.get("raw_previous_value"), source.get("original_unit")
                )
            )
        st.code(snapshot["source_fingerprint_sha256"], language=None)
        for limitation in snapshot["limitations"]:
            st.write(f"- {limitation}")

    _render_public_financial_reconciliation(snapshot)
    review = _render_financial_snapshot_review(snapshot)
    if review["status"] == "pending_human_review":
        st.button(
            "完成五项人工复核后才能导出底稿",
            disabled=True,
            width="stretch",
            key=f"snapshot_review_export_locked_{review['review_id']}",
        )
        st.warning(
            "自动提取候选尚未完成逐项人工复核，因此当前没有可导出的"
            "核验底稿。"
        )
    else:
        try:
            review_workpaper = build_exportable_review_workpaper(review)
            review_json = serialise_review_workpaper(review_workpaper)
        except FinancialSnapshotReviewError as error:
            st.error(str(error))
        else:
            st.success(
                "五项核心数字均已作出人工决定。被驳回的项目仍保持缺失，"
                "不会被当作有效数值计算。"
            )
            st.download_button(
                "下载人工复核财务底稿（JSON）",
                data=review_json,
                file_name=(
                    f"{company['code']}_{company['name']}_年报人工复核底稿_"
                    f"{report['report_year']}.json"
                ),
                mime="application/json",
                width="stretch",
                key=f"snapshot_review_export_{review['review_id']}",
            )
            review_already_written = _financial_review_is_in_research_case(
                company,
                review_workpaper.get("review_id"),
            )
            if review_already_written:
                st.success("这次人工复核已经写入当前公司的研究案件。")
                if st.button(
                    "返回研究案件查看更新",
                    width="stretch",
                    key=f"snapshot_review_open_case_{review['review_id']}",
                ):
                    _switch_page("workspace")
            else:
                if st.button(
                    "确认复核完成并写入研究案件",
                    type="primary",
                    width="stretch",
                    disabled=not _research_case_write_ready(),
                    key=f"snapshot_review_write_case_{review['review_id']}",
                ):
                    _write_financial_review_to_research_case(
                        company,
                        review_workpaper,
                    )
                    st.rerun()
                if not _research_case_write_ready():
                    st.caption(
                        "正在读取或保存本机案件档案。为避免覆盖其他标签页的"
                        "进度，写入按钮会在同步完成后开放。"
                    )
    st.caption(
        "复核流程只保存结构化数字、短摘录、页码和PDF指纹；"
        "不保存源PDF，也不构成投资建议。"
    )
    show_product_footer()


def _write_annual_qa_to_research_case(
    company: CompanyIdentity,
    *,
    report_name: str,
    source_url: str,
    source_fingerprint_sha256: str,
    report_published_date: str,
    question: str,
    final_run: Mapping[str, object],
    audit_record: Mapping[str, object],
) -> None:
    """Write one verifier-approved page-cited Q&A run into the same case."""
    if not _research_case_write_ready():
        st.session_state["_wfz_annual_qa_case_writeback_error"] = (
            "本机案件档案尚未完成读取或上一项更新仍在保存；"
            "为防止覆盖进度，本次问答没有写入案件。"
        )
        return

    original_store = _research_case_store_snapshot()
    try:
        working_store, case = _ensure_company_research_case(
            original_store,
            company,
        )
        patch = build_annual_report_qa_case_patch(
            case,
            report_name=report_name,
            source_url=source_url,
            source_fingerprint_sha256=source_fingerprint_sha256,
            report_published_date=report_published_date,
            question=question,
            final_run=final_run,
            audit_record=audit_record,
            emitted_at=datetime.now(timezone.utc).isoformat(
                timespec="seconds"
            ),
        )
        already_applied = patch["patch_id"] in case["applied_patch_ids"]
        updated_store = _reduce_research_case_command(
            working_store,
            "apply_patch",
            patch=patch,
        )
        if updated_store != original_store:
            _stage_research_case_store(
                updated_store,
                base_store_revision=int(original_store["store_revision"]),
            )
    except (
        KeyError,
        TypeError,
        ValueError,
        ResearchCaseCapacityError,
        ResearchCaseConflictError,
        ResearchCaseValidationError,
    ) as error:
        st.session_state["_wfz_annual_qa_case_writeback_error"] = str(error)
        return

    st.session_state["_wfz_annual_qa_case_writeback_notice"] = (
        "这次年报问答已经存在于同一份研究案件，没有重复写入。"
        if already_applied
        else (
            "年报问答的官方原文短摘录、精确页码与文件指纹已写入同一份"
            "研究案件；AI生成结论只作为分析输出，不会冒充已确认事实。"
        )
    )


def render_annual_report_page() -> None:
    """Render the existing PDF evidence workflow as a dedicated subpage."""
    apply_product_theme()
    _sync_research_case_store()
    show_compact_page_header(
        "08 / 年报与证据 · ANNUAL REPORT",
        "年报与证据分析",
        "上传公开年度报告，按页提取文字、计算财务指标并生成可追溯答案。",
    )
    _render_research_case_storage_notice()
    annual_case_error = st.session_state.pop(
        "_wfz_annual_qa_case_writeback_error",
        None,
    )
    if isinstance(annual_case_error, str) and annual_case_error:
        st.error(f"写入研究案件失败：{annual_case_error}")
    annual_case_notice = st.session_state.pop(
        "_wfz_annual_qa_case_writeback_notice",
        None,
    )
    if isinstance(annual_case_notice, str) and annual_case_notice:
        st.success(annual_case_notice)
        if st.button(
            "返回研究案件查看本次更新",
            width="stretch",
            key="annual_qa_return_to_case",
        ):
            _switch_page("workspace")
    company = _selected_company()
    if company is not None:
        _show_company_banner(company)
        if (
            company["code"] in verified_financial_history_codes()
            and st.button(
                "查看已核验多年财务趋势",
                width="stretch",
            )
        ):
            _switch_page("financial_trend")
    show_chinese_user_guide()

    if company is not None:
        end_date = date.today()
        start_date = end_date - timedelta(days=550)
        latest_report = None
        try:
            announcements = load_company_announcements(
                company["code"],
                start_date.isoformat(),
                end_date.isoformat(),
                "年报",
            )
            latest_report = select_latest_annual_report(announcements)
        except (DataSourceError, ValueError):
            st.warning(
                "官方年报目录暂时无法同步，手工上传公开年报仍可正常使用。"
            )

        if latest_report is not None:
            with st.container(border=True):
                st.markdown("#### 已核验的最新完整年度报告")
                st.write(str(latest_report["title"]))
                st.caption(
                    f"公告日期：{latest_report['date'].isoformat()}｜"
                    "来源：巨潮资讯。自动载入为测试版，原文链接始终保留。"
                )
                report_columns = st.columns(2)
                report_columns[0].link_button(
                    "查看官方原文",
                    str(latest_report["url"]),
                    width="stretch",
                )
                auto_load_requested = report_columns[1].button(
                    "自动载入并分析",
                    type="primary",
                    width="stretch",
                    key=f"auto_load_{company['canonical_code']}",
                )

            if auto_load_requested:
                report_title = str(latest_report["title"]).replace(
                    "/",
                    "_",
                )
                st.session_state["automatic_annual_report"] = {
                    "company_code": company["code"],
                    "name": f"{company['code']}_{report_title}.pdf",
                    "url": str(latest_report["url"]),
                    "published_date": latest_report["date"].isoformat(),
                }
                st.success(
                    "已选择官方年报。系统会先复用本次会话已有的解析结果；"
                    "只有首次分析才会下载原文。"
                )
        else:
            st.info(
                "当前没有找到可自动载入的完整年度报告，"
                "你仍可使用下方手工上传入口。"
            )

    st.markdown(
        (
            '<div class="wfz-section-label">'
            '01 / 年度报告智能解析 · DOCUMENT INTELLIGENCE'
            '</div>'
        ),
        unsafe_allow_html=True,
    )
    st.subheader("年度报告智能解析 / Annual Report")
    st.write(
        "上传年度报告 PDF 后，系统将按页提取文本并保留原始页码，"
        "便于后续分析引用和追溯证据。"
    )
    uploaded_report = st.file_uploader(
        "上传年度报告 PDF",
        type=["pdf"],
        help=(
            "请使用公开年度报告，不要上传个人或机密财务资料；"
            "手工上传文件上限为 32 MB。"
        ),
    )
    report_max_bytes = MANUAL_PDF_MAX_BYTES
    report_name: str | None = None
    report_source_key: str | None = None
    report_source_url: str | None = None
    report_published_date: str | None = None
    report_fingerprint_sha256: str | None = None
    report_company_confirmed = False
    report_bytes: bytes | None = None
    manual_report_size: int | None = None
    extracted_pages: list[ExtractedPage] | None = None

    if uploaded_report is not None:
        report_name = str(uploaded_report.name)
        upload_view = uploaded_report.getbuffer()
        try:
            manual_report_size = upload_view.nbytes
            report_fingerprint_sha256 = sha256(upload_view).hexdigest()
            report_source_key = f"upload:{report_fingerprint_sha256}"
        finally:
            upload_view.release()
        st.caption(
            "手工上传仍可完成本页分析；如需把问答证据写入研究案件，"
            "还需要公开原文链接和真实公告日期。"
        )
        manual_source_url = st.text_input(
            "该报告的公开原文链接（写入案件时必填）",
            placeholder="https://static.cninfo.com.cn/.../report.PDF",
            key=(
                "manual_annual_report_source_url_"
                f"{report_fingerprint_sha256[:12]}"
            ),
        )
        manual_published_date = st.date_input(
            "该报告的公告日期（写入案件时必填）",
            value=None,
            key=(
                "manual_annual_report_published_date_"
                f"{report_fingerprint_sha256[:12]}"
            ),
        )
        if manual_source_url.strip():
            report_source_url = manual_source_url.strip()
        if isinstance(manual_published_date, date):
            report_published_date = manual_published_date.isoformat()
        if company is not None:
            report_company_confirmed = st.checkbox(
                f"我已核对：这份报告属于 {company['name']} "
                f"（{company['canonical_code']}）",
                value=False,
                key=(
                    "manual_annual_report_company_confirmed_"
                    f"{company['canonical_code']}_"
                    f"{report_fingerprint_sha256[:12]}"
                ),
                help=(
                    "只影响是否写入研究案件；不勾选仍可在本页临时分析。"
                ),
            )

    automatic_report = st.session_state.get("automatic_annual_report")
    if (
        uploaded_report is None
        and company is not None
        and isinstance(automatic_report, dict)
        and automatic_report.get("company_code") == company["code"]
    ):
        report_name = str(automatic_report["name"])
        report_source_key = f"official:{automatic_report['url']}"
        report_source_url = str(automatic_report["url"])
        raw_published_date = automatic_report.get("published_date")
        if isinstance(raw_published_date, str):
            report_published_date = raw_published_date
        report_company_confirmed = True
        report_max_bytes = GENERAL_OFFICIAL_PDF_MAX_BYTES
        st.caption(
            "当前使用服务器临时载入的官方年报；"
            "你也可以上传PDF来替换本次分析对象。"
        )

    expected_report_canonical_code = (
        company["canonical_code"] if company is not None else "UNASSIGNED"
    )
    cached_artifact = _normalise_annual_report_parsed_artifact(
        st.session_state.get(ANNUAL_REPORT_PARSED_SESSION_KEY),
        expected_canonical_code=expected_report_canonical_code,
    )
    if (
        cached_artifact is not None
        and cached_artifact["source_key"] == report_source_key
        and cached_artifact["name"] == report_name
    ):
        extracted_pages = cached_artifact["pages"]  # type: ignore[assignment]
        report_fingerprint_sha256 = str(
            cached_artifact["source_fingerprint_sha256"]
        )

    if (
        manual_report_size is not None
        and manual_report_size > MANUAL_PDF_MAX_BYTES
    ):
        st.error(
            "该 PDF 超过手工上传的 32 MB 上限。请使用官方链接查看原文，"
            "或上传体积更小的公开年报。"
        )
        show_product_footer()
        return

    if uploaded_report is not None and extracted_pages is None:
        report_bytes = uploaded_report.getvalue()

    if (
        report_source_key is not None
        and extracted_pages is None
        and report_bytes is None
        and isinstance(automatic_report, dict)
        and report_source_key.startswith("official:")
    ):
        try:
            with st.spinner("正在从官方披露地址临时载入年报……"):
                report_bytes = load_official_annual_report(
                    str(automatic_report["url"])
                )
        except (DataSourceError, ValueError) as error:
            st.error(str(error))
            st.info("请打开官方原文下载PDF，再使用下方上传入口。")

    if report_name is not None and report_source_key is not None:
        if report_bytes is not None and len(report_bytes) > report_max_bytes:
            st.error(
                "该 PDF 超过当前流程允许的大小上限。手工上传最多 32 MB；"
                "官方自动载入最多 45 MB。请使用官方链接查看原文，或上传"
                "体积更小的公开年报。"
            )
            report_bytes = None
            gc.collect()
            show_product_footer()
            return

        if extracted_pages is None and report_bytes is not None:
            report_fingerprint_sha256 = sha256(report_bytes).hexdigest()
            try:
                with st.spinner("正在读取年度报告……"):
                    extracted_pages = read_uploaded_pdf(
                        report_bytes,
                        report_max_bytes,
                    )
            except ValueError as error:
                st.error(str(error))
            except MemoryError:
                st.error(
                    "该报告解析所需内存超过当前服务器的安全范围，"
                    "系统已停止本次任务，并且没有展示不完整证据。"
                )
            else:
                st.session_state[ANNUAL_REPORT_PARSED_SESSION_KEY] = {
                    "canonical_code": expected_report_canonical_code,
                    "source_fingerprint_sha256": report_fingerprint_sha256,
                    "source_key": report_source_key,
                    "name": report_name,
                    "pages": extracted_pages,
                }
            finally:
                # The session keeps one bounded, text-only artifact.  Never
                # keep source PDF bytes or duplicate retrieval chunks across
                # Streamlit reruns on the small free-server instance.
                report_bytes = None
                gc.collect()

        if extracted_pages is not None:
            st.success(
                f"{report_name} 读取成功，共 "
                f"{len(extracted_pages)} 页。"
            )
            extracted_figures = find_income_statement_figures(
                (
                    (page["page_number"], page["text"])
                    for page in extracted_pages
                )
            )
            balance_sheet_figures = find_balance_sheet_figures(
                (
                    (page["page_number"], page["text"])
                    for page in extracted_pages
                )
            )
            cash_flow_figures = find_cash_flow_figures(
                (
                    (page["page_number"], page["text"])
                    for page in extracted_pages
                )
            )
            st.markdown("#### 三张报表自动核验")
            statement_columns = st.columns(3)
            statement_checks = (
                ("合并利润表", extracted_figures),
                ("合并资产负债表", balance_sheet_figures),
                ("合并现金流量表", cash_flow_figures),
            )
            for statement_column, (statement_name, figures) in zip(
                statement_columns,
                statement_checks,
            ):
                if figures is None:
                    statement_column.warning(f"{statement_name}：尚未识别")
                else:
                    statement_column.success(
                        f"{statement_name}：已核验\n\n"
                        f"PDF 第 {_statement_page_label(figures)} 页"
                    )
            if any(figures is None for _, figures in statement_checks):
                st.caption(
                    "系统只展示完成标签识别和勾稽验证的报表；"
                    "没有通过验证的数字不会被猜测补全。"
                )

            default_page_index = (
                extracted_figures["page_number"] - 1
                if extracted_figures is not None
                else 0
            )
            selected_page_number = st.selectbox(
                "选择要预览的 PDF 页码",
                options=[page["page_number"] for page in extracted_pages],
                index=default_page_index,
            )
            selected_page = extracted_pages[selected_page_number - 1]
            page_text = selected_page["text"].strip()

            if page_text:
                st.text_area(
                    f"提取文本——PDF 第 {selected_page_number} 页",
                    value=page_text,
                    height=260,
                    disabled=True,
                )
            else:
                st.warning(
                    f"PDF 第 {selected_page_number} 页没有可提取文本，"
                    "该页可能是扫描图片。"
                )
            st.caption(
                f"证据来源：{report_name}，"
                f"PDF 第 {selected_page_number} 页。"
            )

            st.subheader("基于证据向年报提问 / Evidence Q&A")
            st.write(
                "输入财务问题后，系统只使用检索到的年报原文生成答案，"
                "每条证据均保留对应 PDF 页码。"
            )
            use_llm_agent = st.toggle(
                "使用 LLM 综合分析（需要 OpenAI API 额度）",
                value=False,
                help=(
                    "只有本地 Verifier 通过证据检查后才会调用一次 API；"
                    "关闭后仍可使用全部本地检索、计算和验证功能。"
                ),
            )
            with st.form("report_evidence_search_form"):
                evidence_query = st.text_input(
                    "财务问题或主题",
                    placeholder=(
                        "示例：为什么经营现金流增加？"
                    ),
                )
                search_evidence = st.form_submit_button(
                    "生成带页码的证据答案",
                    type="primary",
                    width="stretch",
                )

            if search_evidence:
                if not evidence_query.strip():
                    st.warning("请先输入财务问题或主题。")
                else:
                    route_decision = route_question(evidence_query)
                    show_route_decision(route_decision)
                    report_chunks = build_search_chunks(extracted_pages)
                    initial_run = run_agent_workflow(
                        query=evidence_query,
                        chunks=report_chunks,
                        route=route_decision,
                        income_figures=extracted_figures,
                        balance_figures=balance_sheet_figures,
                    )
                    metric_result = initial_run["metric_result"]
                    if metric_result is not None:
                        show_metric_tool_result(metric_result)

                    escalation_decision = decide_adaptive_escalation(
                        current_route=route_decision,
                        answer=initial_run["answer"],
                        skeptical_review=initial_run["skeptical_review"],
                        verification=initial_run["verification"],
                        results=initial_run["results"],
                        metric_available=(
                            metric_result["is_available"]
                            if metric_result is not None
                            else None
                        ),
                    )
                    show_escalation_decision(escalation_decision)

                    if escalation_decision["escalated"]:
                        final_run = run_agent_workflow(
                            query=evidence_query,
                            chunks=report_chunks,
                            route=escalation_decision["route"],
                            income_figures=extracted_figures,
                            balance_figures=balance_sheet_figures,
                            existing_metric_result=metric_result,
                        )
                    else:
                        final_run = initial_run

                    show_agent_trace(
                        initial_run=initial_run,
                        final_run=final_run,
                        escalated=escalation_decision["escalated"],
                    )

                    evidence_results = final_run["results"]
                    answer_result = final_run["answer"]
                    skeptical_result = final_run["skeptical_review"]
                    verification_result = final_run["verification"]
                    llm_result: LLMAnalystRun | None = None
                    if use_llm_agent:
                        with st.spinner(
                            "LLM Agent 正在综合已验证证据……"
                        ):
                            llm_result = run_llm_analyst(
                                query=evidence_query,
                                answer=answer_result,
                                skeptical_review=skeptical_result,
                                verification=verification_result,
                                metric_result=final_run["metric_result"],
                            )

                    audit_record = build_agent_audit_record(
                        report_name=report_name,
                        initial_route=route_decision,
                        escalation=escalation_decision,
                        initial_run=initial_run,
                        final_run=final_run,
                    )
                    audit_record["llm_analyst"] = (
                        serialise_llm_run(llm_result)
                        if llm_result is not None
                        else {
                            "status": "user_disabled",
                            "summary": (
                                "The user disabled the optional LLM "
                                "synthesis step."
                            ),
                        }
                    )
                    st.download_button(
                        "下载 Agent 审计记录（JSON）",
                        data=json.dumps(
                            audit_record,
                            ensure_ascii=False,
                            indent=2,
                        ),
                        file_name="agent_audit_trace.json",
                        mime="application/json",
                        width="stretch",
                    )

                    verification_status = (
                        verification_result.get("status")
                        if isinstance(verification_result, Mapping)
                        else None
                    )
                    answer_supported = (
                        answer_result.get("is_supported") is True
                        if isinstance(answer_result, Mapping)
                        else False
                    )
                    case_write_reason: str | None = None
                    if company is None:
                        case_write_reason = (
                            "尚未选择公司，因此本次回答只在本页展示，"
                            "不会写入任何研究案件。"
                        )
                    elif not report_company_confirmed:
                        case_write_reason = (
                            "尚未确认手工报告属于当前公司，因此本次回答"
                            "不会写入研究案件。"
                        )
                    elif not report_source_url or not report_published_date:
                        case_write_reason = (
                            "缺少可核验的官方原文链接或公告日期，因此本次回答"
                            "不会写入研究案件。"
                        )
                    elif report_fingerprint_sha256 is None:
                        case_write_reason = (
                            "缺少本次PDF的真实SHA-256文件指纹，因此本次回答"
                            "不会写入研究案件。"
                        )
                    elif (
                        not evidence_results
                        or not answer_supported
                        or verification_status
                        not in {"approved", "approved_with_caveats"}
                    ):
                        case_write_reason = (
                            "Verifier没有完成可写入案件的证据核验；"
                            "系统不会把证据不足的回答保存成研究事实。"
                        )
                    else:
                        _write_annual_qa_to_research_case(
                            company,
                            report_name=report_name,
                            source_url=report_source_url,
                            source_fingerprint_sha256=(
                                report_fingerprint_sha256
                            ),
                            report_published_date=report_published_date,
                            question=evidence_query.strip(),
                            final_run=final_run,
                            audit_record=audit_record,
                        )
                        annual_case_error = st.session_state.pop(
                            "_wfz_annual_qa_case_writeback_error",
                            None,
                        )
                        if (
                            isinstance(annual_case_error, str)
                            and annual_case_error
                        ):
                            st.error(
                                "写入研究案件失败："
                                f"{annual_case_error}"
                            )
                        annual_case_notice = st.session_state.pop(
                            "_wfz_annual_qa_case_writeback_notice",
                            None,
                        )
                        if (
                            isinstance(annual_case_notice, str)
                            and annual_case_notice
                        ):
                            st.success(annual_case_notice)
                    if case_write_reason is not None:
                        st.caption(case_write_reason)

                    if not evidence_results:
                        st.warning(
                            "没有找到足够相关的年报证据。请尝试输入更具体的"
                            "财务术语。"
                        )
                    else:
                        assert answer_result is not None
                        assert skeptical_result is not None
                        assert verification_result is not None
                        st.markdown("#### 基于证据的回答")
                        if not answer_result["is_supported"]:
                            st.warning(answer_result["conclusion"])
                            st.caption(answer_result["limitation"])
                            show_verification_result(verification_result)
                            if llm_result is not None:
                                show_llm_analyst_result(llm_result)
                        else:
                            st.info(answer_result["conclusion"])
                            st.markdown("**证据支持要点**")
                            for point in answer_result["key_points"]:
                                st.markdown(
                                    f"- {point['text']} "
                                    f"**[PDF 第 "
                                    f"{point['page_number']} 页]**"
                                )
                            st.caption(answer_result["limitation"])
                            st.markdown("#### Skeptic Mode / 反方检查")
                            if skeptical_result["challenges"]:
                                st.warning(skeptical_result["summary"])
                                for challenge in skeptical_result["challenges"]:
                                    st.markdown(
                                        f"- {challenge['excerpt']} "
                                        f"**[PDF 第 "
                                        f"{challenge['page_number']} 页]**"
                                    )
                            else:
                                st.info(skeptical_result["summary"])
                            st.caption(skeptical_result["limitation"])
                            show_verification_result(verification_result)
                            if llm_result is not None:
                                show_llm_analyst_result(llm_result)
                            st.markdown("#### 年报原文证据")
                            st.caption(
                                "以下原文按财务术语相关性排序。"
                            )
                            for result_number, result in enumerate(
                                evidence_results,
                                start=1,
                            ):
                                matched_terms = ", ".join(
                                    result["matched_terms"]
                                )
                                matched_concepts = ", ".join(
                                    result.get("matched_concepts", [])
                                )
                                with st.expander(
                                    f"{result_number}. PDF 第 "
                                    f"{result['page_number']} 页",
                                    expanded=result_number == 1,
                                ):
                                    st.text(result["text"])
                                    if matched_concepts:
                                        st.caption(
                                            "识别的财务概念："
                                            f"{matched_concepts}."
                                        )
                                    semantic_score = result.get(
                                        "semantic_score"
                                    )
                                    semantic_text = (
                                        f"{semantic_score:.3f}"
                                        if semantic_score is not None
                                        else "unavailable"
                                    )
                                    st.caption(
                                        "检索方法："
                                        f"{result.get('retrieval_method', 'lexical')}; "
                                        f"本地语义相似度："
                                        f"{semantic_text}."
                                    )
                                    st.caption(
                                        f"匹配词：{matched_terms}。证据来源："
                                        f"{report_name}，PDF 第 "
                                        f"{result['page_number']} 页。"
                                    )

            st.subheader("问答质量基准 / Quality Benchmark")
            st.caption(
                "Tesco 2026 回归基准由人工定义正确的路由、计算、"
                "来源页码、升级、质疑和安全拒答；它不是模型自报的"
                "置信度。"
            )
            if report_name == "tesco_annual_report_2026.pdf":
                if st.button(
                    "运行 10 个案例的质量基准",
                    width="stretch",
                ):
                    with st.spinner("正在评估完整 Agent 工作流……"):
                        benchmark_results, benchmark_summary = (
                            run_uploaded_qa_benchmark(extracted_pages)
                        )
                    st.session_state["tesco_qa_benchmark"] = {
                        "report_name": report_name,
                        "results": benchmark_results,
                        "summary": benchmark_summary,
                    }

                stored_benchmark = st.session_state.get(
                    "tesco_qa_benchmark"
                )
                if (
                    stored_benchmark is not None
                    and stored_benchmark["report_name"]
                    == report_name
                ):
                    show_qa_benchmark_results(
                        results=stored_benchmark["results"],
                        summary=stored_benchmark["summary"],
                    )
            else:
                st.info(
                    "当前质量基准专门针对 Tesco 2026 年报，"
                    "因此不会应用于本文件。"
                )

            if extracted_figures is not None:
                current_revenue = extracted_figures["current_revenue"]
                previous_revenue = extracted_figures["previous_revenue"]
                current_net_profit = extracted_figures["current_net_profit"]
                previous_net_profit = extracted_figures["previous_net_profit"]
                unit = extracted_figures["unit"] or "报告单位"

                st.subheader("自动提取：收入与利润")
                st.caption(
                    "Python 扫描年报，精确匹配利润表行标签，"
                    "并选取各期间的 Total（合计）列。"
                )
                revenue_column, profit_column = st.columns(2)
                revenue_column.metric(
                    f"营业收入 ({unit})",
                    f"{current_revenue:,.0f}",
                    delta=(
                        f"{current_revenue - previous_revenue:+,.0f} "
                        "较上期"
                    ),
                )
                profit_column.metric(
                    f"年度净利润 ({unit})",
                    f"{current_net_profit:,.0f}",
                    delta=(
                        f"{current_net_profit - previous_net_profit:+,.0f} "
                        "较上期"
                    ),
                )
                st.caption(
                    f"上期合计：营业收入 {previous_revenue:,.0f} {unit}；"
                    f"年度净利润 {previous_net_profit:,.0f} {unit}。"
                )

                if current_revenue != 0 and previous_revenue != 0:
                    automatic_growth = revenue_growth(
                        previous_revenue=previous_revenue,
                        current_revenue=current_revenue,
                    )
                    automatic_margin = net_profit_margin(
                        revenue=current_revenue,
                        net_profit=current_net_profit,
                    )
                    previous_margin = net_profit_margin(
                        revenue=previous_revenue,
                        net_profit=previous_net_profit,
                    )
                    margin_change_points = (
                        automatic_margin - previous_margin
                    ) * 100

                    growth_column, margin_column = st.columns(2)
                    growth_column.metric(
                        "报告口径收入增长率",
                        f"{automatic_growth:.1%}",
                    )
                    margin_column.metric(
                        "净利润率",
                        f"{automatic_margin:.1%}",
                        delta=(
                            f"{margin_change_points:+.1f} 个百分点，较上期"
                        ),
                    )
                    st.caption(
                        f"上期净利润率：{previous_margin:.1%}。"
                    )
                else:
                    st.warning(
                        "当本期或上期收入为零时，系统不会计算增长率和"
                        "利润率比较。"
                    )

                current_weeks = extracted_figures["current_period_weeks"]
                previous_weeks = extracted_figures["previous_period_weeks"]
                if (
                    current_weeks is not None
                    and previous_weeks is not None
                    and current_weeks != previous_weeks
                ):
                    st.warning(
                        f"可比性提示：本期包含 {current_weeks} 周，"
                        f"上期包含 {previous_weeks} 周，因此报告增长率"
                        "并非严格的同口径比较。"
                    )

                st.caption(
                    "证据行：营业收入 / Revenue 与归母净利润 / "
                    "Profit for the year，PDF 第 "
                    f"{_statement_page_label(extracted_figures)} 页。"
                )
                st.info(
                    "如果报表结构或行标签不符合预期，提取器会停止，"
                    "不会猜测财务数字。"
                )

            if balance_sheet_figures is not None:
                current_resources = balance_sheet_figures["current_resources"]
                previous_resources = balance_sheet_figures["previous_resources"]
                extracted_current_liabilities = balance_sheet_figures[
                    "current_liabilities"
                ]
                previous_current_liabilities = balance_sheet_figures[
                    "previous_liabilities"
                ]
                current_liquidity_ratio = current_ratio(
                    current_assets=current_resources,
                    current_liabilities=extracted_current_liabilities,
                )
                previous_liquidity_ratio = current_ratio(
                    current_assets=previous_resources,
                    current_liabilities=previous_current_liabilities,
                )
                liquidity_ratio_change = (
                    current_liquidity_ratio - previous_liquidity_ratio
                )
                net_current_position = balance_sheet_figures[
                    "current_net_current_liabilities"
                ]
                assets_held_for_sale = balance_sheet_figures[
                    "current_assets_held_for_sale"
                ]
                liquidity_unit = (
                    balance_sheet_figures["unit"] or "报告单位"
                )
                is_chinese_balance_sheet = (
                    balance_sheet_figures.get("statement_format")
                    == "chinese_a_share"
                )

                st.subheader("自动提取：流动性")
                if is_chinese_balance_sheet:
                    st.caption(
                        "Python 核对流动资产、非流动资产和资产总计，"
                        "并用流动资产减去流动负债计算净营运资金。"
                    )
                else:
                    st.caption(
                        "Python 将流动资源减去流动负债，并与报表中的"
                        "净流动负债行进行勾稽核对。"
                    )
                resources_column, liabilities_column = st.columns(2)
                resources_column.metric(
                    (
                        f"流动资产 ({liquidity_unit})"
                        if is_chinese_balance_sheet
                        else f"流动资源 ({liquidity_unit})"
                    ),
                    f"{current_resources:,.0f}",
                )
                liabilities_column.metric(
                    f"流动负债 ({liquidity_unit})",
                    f"{extracted_current_liabilities:,.0f}",
                )
                ratio_column, net_current_column = st.columns(2)
                ratio_column.metric(
                    "流动比率",
                    f"{current_liquidity_ratio:.2f}x",
                    delta=(
                        f"{liquidity_ratio_change:+.2f}x，较上期"
                    ),
                )
                net_current_column.metric(
                    (
                        f"净营运资金 ({liquidity_unit})"
                        if is_chinese_balance_sheet
                        else f"净流动负债 ({liquidity_unit})"
                    ),
                    f"{net_current_position:,.0f}",
                )
                if is_chinese_balance_sheet:
                    st.caption(
                        "中国报表中的持有待售资产已经包含在流动资产"
                        f"合计内。本期流动资产合计：{current_resources:,.0f} "
                        f"{liquidity_unit}；上期流动比率："
                        f"{previous_liquidity_ratio:.2f}x。"
                    )
                else:
                    st.caption(
                        f"流动资源 = 流动资产小计 "
                        f"{balance_sheet_figures['current_assets_subtotal']:,.0f} "
                        f"+ 待售资产 "
                        f"{assets_held_for_sale:,.0f} {liquidity_unit}. "
                        f"上期流动比率：{previous_liquidity_ratio:.2f}x。"
                    )
                if current_liquidity_ratio < 1:
                    st.warning(
                        "报告日流动资源低于流动负债，表明营运资金为负；"
                        "但这本身不能证明企业资不抵债，还需结合现金流"
                        "和商业模式判断。"
                    )
                if is_chinese_balance_sheet:
                    st.caption(
                        "证据行：流动资产合计、非流动资产合计、资产总计、"
                        "流动负债合计，PDF 第 "
                        f"{_statement_page_label(balance_sheet_figures)} 页。"
                    )
                else:
                    st.caption(
                        "证据行：Current assets、Non-current assets "
                        "classified as held for sale、Current liabilities "
                        "与 Net current liabilities，PDF 第 "
                        f"{_statement_page_label(balance_sheet_figures)} 页。"
                    )

                extracted_total_assets = balance_sheet_figures[
                    "current_total_assets"
                ]
                previous_total_assets = balance_sheet_figures[
                    "previous_total_assets"
                ]
                extracted_total_liabilities = balance_sheet_figures[
                    "current_total_liabilities"
                ]
                previous_total_liabilities = balance_sheet_figures[
                    "previous_total_liabilities"
                ]
                automatic_leverage = liabilities_to_assets_ratio(
                    total_assets=extracted_total_assets,
                    total_liabilities=extracted_total_liabilities,
                )
                previous_leverage = liabilities_to_assets_ratio(
                    total_assets=previous_total_assets,
                    total_liabilities=previous_total_liabilities,
                )
                leverage_change_points = (
                    automatic_leverage - previous_leverage
                ) * 100

                st.subheader("自动提取：杠杆与资本结构")
                if is_chinese_balance_sheet:
                    st.caption(
                        "Python 分别验证流动与非流动项目之和，并核对"
                        "资产总计 = 负债合计 + 所有者权益合计。"
                    )
                else:
                    st.caption(
                        "Python 汇总流动与非流动项目，并验证总资产减"
                        "总负债等于报表净资产。"
                    )
                total_assets_column, total_liabilities_column = st.columns(2)
                total_assets_column.metric(
                    f"总资产 ({liquidity_unit})",
                    f"{extracted_total_assets:,.0f}",
                )
                total_liabilities_column.metric(
                    f"总负债 ({liquidity_unit})",
                    f"{extracted_total_liabilities:,.0f}",
                )
                leverage_column, net_assets_column = st.columns(2)
                leverage_column.metric(
                    "资产负债率",
                    f"{automatic_leverage:.1%}",
                    delta=(
                        f"{leverage_change_points:+.1f} 个百分点，较上期"
                    ),
                )
                net_assets_column.metric(
                    f"净资产 ({liquidity_unit})",
                    f"{balance_sheet_figures['current_net_assets']:,.0f}",
                )
                st.caption(
                    f"资产负债表勾稽：{extracted_total_assets:,.0f} − "
                    f"{extracted_total_liabilities:,.0f} = "
                    f"{balance_sheet_figures['current_net_assets']:,.0f} "
                    f"{liquidity_unit}。上期资产负债率："
                    f"{previous_leverage:.1%}。"
                )
                st.info(
                    "该比率反映资产负债表结构，应结合债务条款、"
                    "租赁负债、现金流和企业商业模式共同分析。"
                )
                if is_chinese_balance_sheet:
                    st.caption(
                        "证据行：资产总计、负债合计与所有者权益合计，"
                        "PDF 第 "
                        f"{_statement_page_label(balance_sheet_figures)} 页。"
                    )
                else:
                    st.caption(
                        "证据部分：非流动资产、流动资源、流动负债、"
                        "非流动负债和净资产，PDF 第 "
                        f"{_statement_page_label(balance_sheet_figures)} 页。"
                    )

            if cash_flow_figures is not None:
                cash_flow_unit = cash_flow_figures["unit"] or "报告单位"
                operating_cash = cash_flow_figures[
                    "current_operating_cash_flow"
                ]
                investing_cash = cash_flow_figures[
                    "current_investing_cash_flow"
                ]
                financing_cash = cash_flow_figures[
                    "current_financing_cash_flow"
                ]
                net_cash_change = cash_flow_figures["current_net_cash_change"]
                opening_cash = cash_flow_figures["current_opening_cash"]
                exchange_effect = cash_flow_figures["current_exchange_effect"]
                ending_cash = cash_flow_figures["current_ending_cash"]
                is_chinese_cash_flow = (
                    cash_flow_figures.get("statement_format")
                    == "chinese_a_share"
                )

                st.subheader("自动提取：现金流")
                st.caption(
                    "Python 同时核对经营、投资、融资三类现金流，"
                    "以及期初至期末现金余额的变动。"
                )
                operating_column, investing_column = st.columns(2)
                operating_column.metric(
                    f"经营活动现金流 ({cash_flow_unit})",
                    f"{operating_cash:,.0f}",
                    delta=(
                        f"{operating_cash - cash_flow_figures[
                            'previous_operating_cash_flow'
                        ]:+,.0f}，较上期"
                    ),
                )
                investing_column.metric(
                    f"投资活动现金流 ({cash_flow_unit})",
                    f"{investing_cash:,.0f}",
                )
                financing_column, ending_cash_column = st.columns(2)
                financing_column.metric(
                    (
                        f"筹资活动现金流 ({cash_flow_unit})"
                        if is_chinese_cash_flow
                        else f"融资活动现金流 ({cash_flow_unit})"
                    ),
                    f"{financing_cash:,.0f}",
                )
                ending_cash_column.metric(
                    (
                        f"期末现金及现金等价物 ({cash_flow_unit})"
                        if is_chinese_cash_flow
                        else f"期末现金 ({cash_flow_unit})"
                    ),
                    f"{ending_cash:,.0f}",
                )
                if is_chinese_cash_flow:
                    st.caption(
                        f"现金流勾稽：{operating_cash:,.0f} + "
                        f"({investing_cash:,.0f}) + "
                        f"({financing_cash:,.0f}) + "
                        f"({exchange_effect:,.0f}) = "
                        f"{net_cash_change:,.0f} {cash_flow_unit} "
                        "现金及现金等价物净增加额。"
                    )
                    st.caption(
                        f"现金余额勾稽：{opening_cash:,.0f} + "
                        f"{net_cash_change:,.0f} = "
                        f"{ending_cash:,.0f} {cash_flow_unit}。"
                    )
                else:
                    st.caption(
                        f"现金流勾稽：{operating_cash:,.0f} + "
                        f"({investing_cash:,.0f}) + "
                        f"({financing_cash:,.0f}) = "
                        f"{net_cash_change:,.0f} {cash_flow_unit} "
                        "净现金变动。"
                    )
                    st.caption(
                        f"现金余额勾稽：{opening_cash:,.0f} + "
                        f"{net_cash_change:,.0f} + "
                        f"({exchange_effect:,.0f}) = "
                        f"{ending_cash:,.0f} {cash_flow_unit}。"
                    )
                current_cash_weeks = cash_flow_figures["current_period_weeks"]
                previous_cash_weeks = cash_flow_figures[
                    "previous_period_weeks"
                ]
                if (
                    current_cash_weeks is not None
                    and previous_cash_weeks is not None
                    and current_cash_weeks != previous_cash_weeks
                ):
                    st.warning(
                        f"现金流可比性提示：本期包含 {current_cash_weeks} "
                        f"周，上期包含 {previous_cash_weeks} 周。"
                    )
                st.info(
                    "经营现金流为正是重要信号，但其质量仍需结合营运资金、"
                    "经常性经营、资本开支和融资需求判断。"
                )
                if is_chinese_cash_flow:
                    st.caption(
                        "证据行：经营、投资和筹资活动现金流量净额；"
                        "汇率影响；现金及现金等价物净增加额；期初与"
                        "期末余额，PDF 第 "
                        f"{_statement_page_label(cash_flow_figures)} 页。"
                    )
                else:
                    st.caption(
                        "证据行：经营、投资和融资净现金流；净现金变动；"
                        "期初与期末现金，PDF 第 "
                        f"{_statement_page_label(cash_flow_figures)} 页。"
                    )
    else:
        st.info(
            "准备好后请上传公开年度报告 PDF。上传内容只用于本次分析，"
            "不会写入公开代码仓库；请勿上传个人或机密资料。"
        )

    st.divider()
    st.markdown(
        (
            '<div class="wfz-section-label">'
            '02 / 手工财务分析 · FINANCIAL WORKBENCH'
            '</div>'
        ),
        unsafe_allow_html=True,
    )
    st.header("手工财务分析工具")

    st.subheader("净利润率")
    st.write(
        "输入同一报告期的营业收入和净利润。计算由 Python 完成，"
        "不是由 AI 猜测生成。"
    )

    currency = st.selectbox(
        "显示货币",
        options=[
            "CNY (¥ 人民币)",
            "GBP (£ 英镑)",
            "USD ($ 美元)",
            "EUR (€ 欧元)",
            "其他 / Other",
        ],
    )

    with st.form("net_profit_margin_form"):
        revenue = st.number_input(
            "营业收入",
            min_value=0.0,
            value=1_200_000.0,
            step=10_000.0,
            help="企业在该报告期披露的营业收入总额。",
        )
        net_profit = st.number_input(
            "净利润",
            value=120_000.0,
            step=10_000.0,
            help="如果企业报告净亏损，请输入负数。",
        )
        calculate = st.form_submit_button(
            "计算净利润率",
            type="primary",
            width="stretch",
        )

    result_area = st.empty()
    if calculate:
        with result_area.container():
            if revenue == 0:
                st.metric("净利润率", "无法计算")
                st.error(
                    "营业收入必须大于零，因为分母为零时无法计算利润率。"
                )
                st.caption(
                    "公式未执行：净利润不能除以零收入。"
                )
            else:
                margin = net_profit_margin(
                    revenue=revenue,
                    net_profit=net_profit,
                )
                st.metric("净利润率", f"{margin:.1%}")
                st.info(explain_net_profit_margin(margin))
                st.caption(
                    f"公式：净利润 ÷ 营业收入 = "
                    f"{net_profit:,.0f} ÷ {revenue:,.0f}"
                )

    with st.expander("如何理解净利润率"):
        st.write(
            "净利润率表示企业每获得一单位收入，最终形成多少净利润或"
            "净亏损。应与企业历史期间及可比公司比较，不同行业的"
            "合理利润率存在差异。"
        )
        st.caption(f"当前显示货币：{currency}")
        st.warning(
            "本工具用于财务分析，不构成投资建议。"
        )

    st.divider()
    st.subheader("营业收入增长率")
    st.write(
        "输入连续两个报告期的营业收入，结果显示本期相对上期的"
        "增长或下降幅度。"
    )

    with st.form("revenue_growth_form"):
        previous_revenue = st.number_input(
            "上期营业收入",
            min_value=0.0,
            value=1_000_000.0,
            step=10_000.0,
        )
        current_revenue = st.number_input(
            "本期营业收入",
            min_value=0.0,
            value=1_200_000.0,
            step=10_000.0,
        )
        calculate_growth = st.form_submit_button(
            "计算收入增长率",
            type="primary",
            width="stretch",
        )

    growth_result_area = st.empty()
    if calculate_growth:
        with growth_result_area.container():
            if previous_revenue == 0:
                st.metric("营业收入增长率", "无法计算")
                st.error(
                    "上期营业收入必须大于零，因为它是增长率公式的分母。"
                )
                st.caption(
                    "公式未执行：收入变动额不能除以零。"
                )
            else:
                growth = revenue_growth(
                    previous_revenue=previous_revenue,
                    current_revenue=current_revenue,
                )
                st.metric("营业收入增长率", f"{growth:.1%}")
                st.info(explain_revenue_growth(growth))
                st.caption(
                    "公式：（本期收入 − 上期收入）÷ 上期收入 = "
                    f"({current_revenue:,.0f} − "
                    f"{previous_revenue:,.0f}) ÷ {previous_revenue:,.0f}"
                )

    with st.expander("如何理解营业收入增长率"):
        st.write(
            "正增长表示收入增加，负增长表示收入下降。应同时分析利润、"
            "现金流、并购处置和汇率影响，避免只看单一增长数字。"
        )
        st.caption(f"当前显示货币：{currency}")

    st.divider()
    st.subheader("流动比率")
    st.write(
        "输入同一报告日的流动资产和流动负债，比较企业短期资源"
        "与短期偿债义务。"
    )

    with st.form("current_ratio_form"):
        current_assets = st.number_input(
            "流动资产",
            min_value=0.0,
            value=1_500_000.0,
            step=10_000.0,
        )
        current_liabilities = st.number_input(
            "流动负债",
            min_value=0.0,
            value=1_000_000.0,
            step=10_000.0,
        )
        calculate_current_ratio = st.form_submit_button(
            "计算流动比率",
            type="primary",
            width="stretch",
        )

    current_ratio_result_area = st.empty()
    if calculate_current_ratio:
        with current_ratio_result_area.container():
            if current_liabilities == 0:
                st.metric("流动比率", "无法计算")
                st.error(
                    "流动负债必须大于零，因为它是流动比率公式的分母。"
                )
                st.caption(
                    "公式未执行：流动资产不能除以零流动负债。"
                )
            else:
                ratio = current_ratio(
                    current_assets=current_assets,
                    current_liabilities=current_liabilities,
                )
                st.metric("流动比率", f"{ratio:.2f}x")
                st.info(explain_current_ratio(ratio))
                st.caption(
                    "公式：流动资产 ÷ 流动负债 = "
                    f"{current_assets:,.0f} ÷ {current_liabilities:,.0f}"
                )

    with st.expander("如何理解流动比率"):
        st.write(
            "较高的流动比率表示流动资产相对更多，但合理水平取决于"
            "行业和商业模式。还应分析现金流、应收账款和存货质量。"
        )
        st.caption(f"当前显示货币：{currency}")

    st.divider()
    st.subheader("资产负债率")
    st.write(
        "输入同一报告日的总资产和总负债，计算负债占资产总额的比例。"
    )

    with st.form("liabilities_to_assets_form"):
        total_assets = st.number_input(
            "总资产",
            min_value=0.0,
            value=5_000_000.0,
            step=10_000.0,
        )
        total_liabilities = st.number_input(
            "总负债",
            min_value=0.0,
            value=2_000_000.0,
            step=10_000.0,
        )
        calculate_leverage = st.form_submit_button(
            "计算资产负债率",
            type="primary",
            width="stretch",
        )

    leverage_result_area = st.empty()
    if calculate_leverage:
        with leverage_result_area.container():
            if total_assets == 0:
                st.metric("资产负债率", "无法计算")
                st.error(
                    "总资产必须大于零，因为它是资产负债率公式的分母。"
                )
                st.caption(
                    "公式未执行：总负债不能除以零总资产。"
                )
            else:
                leverage = liabilities_to_assets_ratio(
                    total_assets=total_assets,
                    total_liabilities=total_liabilities,
                )
                st.metric("资产负债率", f"{leverage:.1%}")
                st.info(explain_liabilities_to_assets_ratio(leverage))
                st.caption(
                    "公式：总负债 ÷ 总资产 = "
                    f"{total_liabilities:,.0f} ÷ {total_assets:,.0f}"
                )

    with st.expander("如何理解资产负债率"):
        st.write(
            "比例越高，说明负债占资产基础的比重越大。应结合历史趋势、"
            "可比公司、债务条款和现金流共同分析。"
        )
        st.caption(f"当前显示货币：{currency}")

    show_product_footer()


def main() -> None:
    """Configure and run the product's multi-page navigation."""
    st.set_page_config(
        page_title="FANGZHENG AI｜金融研究实验室",
        page_icon="🔎",
        layout="wide",
        initial_sidebar_state="auto",
    )
    home_page = st.Page(
        render_home_page,
        title="首页",
        icon="🏠",
        default=True,
    )
    game_page = st.Page(
        render_game_hub_page,
        title="消失的现金",
        icon="🕵️",
    )
    research_terminal_page = st.Page(
        render_research_terminal_page,
        title="研究入口",
        icon="🔎",
        visibility="hidden",
    )
    workspace_page = st.Page(
        render_research_workspace_page,
        title="研究案件",
        icon="🏛️",
    )
    comprehensive_page = st.Page(
        render_comprehensive_research_page,
        title="个股多维诊断 Agent",
        icon="🧠",
        visibility="hidden",
    )
    company_page = st.Page(
        render_company_research_page,
        title="公司证据工作台",
        icon="🏢",
        visibility="hidden",
    )
    evidence_delta_page = st.Page(
        render_evidence_delta_page,
        title="证据增量 Agent",
        icon="🔎",
        visibility="hidden",
    )
    thesis_ledger_page = st.Page(
        render_research_thesis_page,
        title="研究结论账本",
        icon="📚",
        visibility="hidden",
    )
    market_page = st.Page(
        render_market_page,
        title="K线与市场表现",
        icon="📈",
        visibility="hidden",
    )
    volume_turnover_page = st.Page(
        render_volume_turnover_page,
        title="成交量与换手率",
        icon="📊",
        visibility="hidden",
    )
    limit_up_page = st.Page(
        render_limit_up_board_page,
        title="每日涨停板观察台",
        icon="🔥",
        visibility="hidden",
    )
    radar_page = st.Page(
        render_market_radar_page,
        title="自选股任务队列",
        icon="🛰️",
        visibility="hidden",
    )
    anomaly_page = st.Page(
        render_market_anomaly_page,
        title="市场异动 Agent",
        icon="📡",
        visibility="hidden",
    )
    historical_page = st.Page(
        render_historical_lens_page,
        title="Historical Lens",
        icon="🕰️",
        visibility="hidden",
    )
    annual_page = st.Page(
        render_annual_report_page,
        title="年报与证据",
        icon="📄",
        visibility="hidden",
    )
    financial_snapshot_page = st.Page(
        render_financial_snapshot_page,
        title="按需财务快照 Agent",
        icon="⚡",
        visibility="hidden",
    )
    onboarding_page = st.Page(
        render_company_onboarding_page,
        title="已核验公司扩展 Agent",
        icon="🧾",
        visibility="hidden",
    )
    financial_trend_page = st.Page(
        render_financial_trend_page,
        title="财务趋势实验室",
        icon="🧮",
        visibility="hidden",
    )
    financial_anomaly_page = st.Page(
        render_financial_anomaly_explanation_page,
        title="财务异常解释 Agent",
        icon="🧩",
        visibility="hidden",
    )
    comparison_page = st.Page(
        render_cross_company_comparison_page,
        title="跨公司横向比较",
        icon="⚖️",
        visibility="hidden",
    )
    methodology_page = st.Page(
        render_methodology_page,
        title="负责任 AI 与控制",
        icon="🧭",
        visibility="hidden",
    )
    st.session_state["_wfz_page_registry"] = {
        "home": home_page,
        "game": game_page,
        "research_terminal": research_terminal_page,
        "workspace": workspace_page,
        "comprehensive": comprehensive_page,
        "company": company_page,
        "evidence_delta": evidence_delta_page,
        "thesis_ledger": thesis_ledger_page,
        "market": market_page,
        "volume_turnover": volume_turnover_page,
        "limit_up": limit_up_page,
        "radar": radar_page,
        "anomaly": anomaly_page,
        "historical": historical_page,
        "financial_snapshot": financial_snapshot_page,
        "annual": annual_page,
        "onboarding": onboarding_page,
        "financial_trend": financial_trend_page,
        "financial_anomaly": financial_anomaly_page,
        "comparison": comparison_page,
        "methodology": methodology_page,
    }

    navigation = st.navigation(
        [
            home_page,
            game_page,
            workspace_page,
            research_terminal_page,
            comprehensive_page,
            company_page,
            evidence_delta_page,
            thesis_ledger_page,
            market_page,
            volume_turnover_page,
            limit_up_page,
            radar_page,
            anomaly_page,
            historical_page,
            annual_page,
            financial_snapshot_page,
            onboarding_page,
            financial_trend_page,
            financial_anomaly_page,
            comparison_page,
            methodology_page,
        ]
    )
    # Resolve the requested page before browser components can request a rerun.
    # Otherwise an early hydration callback carries the entrypoint's hash and
    # Streamlit falls back to the home page, losing a direct research URL.
    _sync_browser_research_state()
    _sync_cash_game_progress()
    _sync_device_experience()

    _render_research_sidebar_navigation(
        navigation,
        st.session_state["_wfz_page_registry"],
    )
    _render_device_experience_sidebar()
    navigation.run()


if __name__ == "__main__":
    main()
