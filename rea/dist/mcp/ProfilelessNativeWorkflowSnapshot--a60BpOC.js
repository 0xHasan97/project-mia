import { t as __esmMin } from "./rolldown-runtime-BjeaiXFo.js";
import { i as init_configurationErrors, r as NoBinaryOpenError } from "./configurationErrors-CW8M8Dgx.js";
import { n as init_result, r as ok, t as err } from "./result-Dbqc_peo.js";
import { _ as init_localPath, i as jsonValueSchema, m as init_immutableJson, n as init_jsonValue, r as jsonObjectSchema, u as freezeJsonSnapshot, y as localPathStringSchema } from "./jsonValue-CbQQraup.js";
import { B as relationshipCoverageSchema, D as init_evidenceSubject, E as init_canonicalJsonDigestSteps, L as init_relationshipCoverage, N as init_binaryTargetTypes, O as withEvidenceSubjectDeclaration, S as committedProvidersEqual, T as canonicalJsonDigestSteps, a as evidenceLocationSchema, b as analysisProfilesEqual, h as rebindEvidenceToTargetPath, j as RAW_ONLY_ARCHITECTURES, k as BINARY_ARCHITECTURES, m as rebindEvidenceSubjectTargetPath, u as init_evidence, w as init_analysisProfile, x as committedProviderSchema, y as analysisProfileSchema } from "./evidence-DLqlgD-6.js";
import { f as init_evidenceErrors, i as prefixedDigestSchema, l as EvidenceIntegrityError, n as init_digests, s as AnalysisSnapshotMismatchError, t as digestSchema } from "./digests-CCPpV3JP.js";
import { Fo as init_WorkflowAnalysisProfile, Io as workflowAnalysisProfile } from "./createServer-B-PIFsjg.js";
import { Fc as init_rawBinary, Lc as rawBinaryEntryPointSchema, Pc as binaryArchitectureSchema } from "./toolOutputSchemaGroups-BagTVm5Q.js";
import { n as compositeKey, r as init_unicodeCodePointOrder, t as compareUnicodeCodePoints } from "./unicodeCodePointOrder-BezCbTpg.js";
import { a as init_evidenceBundle, c as parseImmutableEvidenceBundle, i as evidenceBundleSchema, r as evidenceBundleForTarget, s as parseEvidenceBundle } from "./evidenceBundle-CB8N3V69.js";
import { i as init_enhancedToolContracts, n as init_officialToolContracts, r as ENHANCED_TOOL_CONTRACTS, t as OFFICIAL_TOOL_CONTRACTS } from "./officialToolContracts-D3SRop0y.js";
import { z } from "zod";
import { createHash } from "node:crypto";
import canonicalize from "canonicalize";

//#region dist/application/binary/SessionProviderPolicy.js
var OFFICIAL_OPERATIONS, ENHANCED_OPERATIONS, routeProviderIdentity, routeAllowsSnapshotReplay;
function init_SessionProviderPolicy() {
	return (init_SessionProviderPolicy = __esmMin((() => {
		init_enhancedToolContracts();
		init_officialToolContracts();
		OFFICIAL_OPERATIONS = new Set(OFFICIAL_TOOL_CONTRACTS.map(({ name }) => name));
		ENHANCED_OPERATIONS = new Set(ENHANCED_TOOL_CONTRACTS.map(({ name }) => name));
		routeProviderIdentity = (route, operation) => {
			let selected = route.binding?.identity ?? route.identity;
			if (operation !== undefined) {
				const exact = route.capabilities.get(operation)?.provider;
				if (exact !== undefined) selected = exact;
				else if (ENHANCED_OPERATIONS.has(operation)) {
					const providers = new Map();
					for (const descriptor of route.capabilities.values()) if (descriptor.available && OFFICIAL_OPERATIONS.has(descriptor.operation)) providers.set(descriptor.provider.id, descriptor.provider);
					if (providers.size === 1) {
						const provider = providers.values().next().value;
						if (provider !== undefined) selected = provider;
					}
				}
			}
			return structuredClone(selected);
		};
		routeAllowsSnapshotReplay = (route, operation) => {
			const descriptor = route?.capabilities.get(operation);
			if (descriptor !== undefined) return descriptor.cachePolicy !== "live";
			return ![...route?.capabilities.values() ?? []].some(({ cachePolicy }) => cachePolicy === "live");
		};
	})))();
}

//#endregion
//#region dist/domain/analysisSnapshot.js
var architectureSchema, formatSchema, kindSchema, subjectBaseSchema, subjectSchema, targetIdentitySchema, targetSchema, bindingSchema, entrySchema, workflowEntrySchema, analysisSnapshotSchema, preparedEntryBrand, preparedEntries, prepareSnapshotEntry, snapshotFileHeaderSchema, parsePreparedAnalysisSnapshot, contentDigest, snapshotContentDigest, evidenceContentDigest, snapshotExecutionProjection, canonicalJson, snapshotTarget, snapshotBinding, snapshotMatchesTarget, snapshotMatchesProfile, snapshotBindingMismatch, snapshotEvidenceForQuery, createAnalysisSnapshotWorkflowEntry, evidenceMatchesEntry, analysisQueryId, createAnalysisSnapshotEntry, validatedSnapshots, parseAnalysisSnapshot, authenticateSnapshot, immutableAnalysisSnapshot, sealSnapshot, restoreSnapshot, hasCanonicalQueryOrder, isCorrespondingEvidence, evidenceQueryKey, entryQueryKey, entryEvidenceKey, workflowEntryQueryKey, workflowEntryEvidenceKey, isWorkflowEvidence, evidenceMatchesWorkflowEntry, evidenceContentMetadata, serializeAnalysisSnapshot;
function init_analysisSnapshot() {
	return (init_analysisSnapshot = __esmMin((() => {
		init_evidenceSubject();
		init_unicodeCodePointOrder();
		init_localPath();
		init_analysisProfile();
		init_binaryTargetTypes();
		init_evidenceBundle();
		init_evidence();
		init_jsonValue();
		init_digests();
		init_canonicalJsonDigestSteps();
		init_immutableJson();
		init_rawBinary();
		init_relationshipCoverage();
		architectureSchema = z.enum(BINARY_ARCHITECTURES);
		formatSchema = z.enum([
			"analysis-database",
			"mach-o",
			"mach-o-universal",
			"elf",
			"pe",
			"dos-mz",
			"dos-com",
			"raw-binary",
			"gamecube-dol",
			"zip",
			"ipa",
			"apk",
			"msix",
			"appx",
			"hap",
			"hsp",
			"app-pack",
			"asar",
			"ines",
			"godot-pck",
			"unityfs",
			"dmg",
			"pkg",
			"intel-hex",
			"srec",
			"esp-image",
			"uf2",
			"dfuse",
			"esp-flash-image",
			"fit",
			"plist",
			"javascript",
			"source-map",
			"uimage"
		]);
		kindSchema = z.enum([
			"executable",
			"database",
			"archive",
			"artifact"
		]);
		subjectBaseSchema = z.object({
			path: localPathStringSchema,
			sha256: digestSchema
		});
		subjectSchema = withEvidenceSubjectDeclaration(subjectBaseSchema);
		targetIdentitySchema = z.object({
			sha256: digestSchema,
			kind: kindSchema,
			architecture: architectureSchema.nullable()
		});
		targetSchema = z.discriminatedUnion("format", [
			targetIdentitySchema.extend({
				format: z.enum(formatSchema.options.filter((format) => format !== "raw-binary" && format !== "gamecube-dol" && format !== "esp-flash-image")),
				architecture: architectureSchema.exclude([...RAW_ONLY_ARCHITECTURES]).nullable()
			}),
			targetIdentitySchema.extend({
				format: z.literal("raw-binary"),
				kind: z.literal("executable"),
				architecture: binaryArchitectureSchema,
				entry_point: rawBinaryEntryPointSchema
			}),
			targetIdentitySchema.extend({
				format: z.literal("gamecube-dol"),
				kind: z.literal("executable"),
				architecture: z.literal("powerpc"),
				entry_point: rawBinaryEntryPointSchema
			}),
			targetIdentitySchema.extend({
				format: z.literal("esp-flash-image"),
				kind: z.literal("archive"),
				architecture: z.null(),
				flash_offset: z.number().int().min(0).max(4294967295).nullable(),
				partition_table_offset: z.number().int().min(0).max(4294967295).nullable()
			})
		]);
		bindingSchema = z.object({
			provider: committedProviderSchema,
			analysis_profile: analysisProfileSchema
		}).superRefine((binding, context) => {
			if (!committedProvidersEqual(binding.provider, binding.analysis_profile.provider)) context.addIssue({
				code: "custom",
				path: ["provider"],
				message: "Snapshot binding provider does not match analysis profile"
			});
		});
		entrySchema = z.object({
			query_id: prefixedDigestSchema("query"),
			operation: z.string().min(1),
			parameters: jsonObjectSchema,
			execution: z.object({
				result: jsonValueSchema,
				raw_result: jsonValueSchema.nullable(),
				provider: committedProviderSchema,
				limitations: z.array(z.string()),
				relationship_coverage: relationshipCoverageSchema.nullable(),
				locations: z.array(evidenceLocationSchema),
				subject: subjectSchema.nullable()
			})
		});
		workflowEntrySchema = entrySchema.extend({ execution: entrySchema.shape.execution.extend({ analysis_profile: analysisProfileSchema }) });
		analysisSnapshotSchema = z.object({
			target: targetSchema,
			binding: bindingSchema,
			entries: z.array(entrySchema),
			workflow_entries: z.array(workflowEntrySchema),
			evidence_bundle: evidenceBundleSchema
		});
		preparedEntryBrand = Symbol("prepared-snapshot-entry");
		preparedEntries = new WeakMap();
		prepareSnapshotEntry = (input, kind) => {
			const handle = Object.freeze({ [preparedEntryBrand]: true });
			if (kind === "provider") {
				const entry = entrySchema.parse(input);
				const { result, raw_result, ...execution } = entry.execution;
				preparedEntries.set(handle, {
					kind,
					entry: {
						...entry,
						execution
					},
					digest: snapshotContentDigest(result, raw_result, execution)
				});
			} else {
				const entry = workflowEntrySchema.parse(input);
				const { result, raw_result, ...execution } = entry.execution;
				preparedEntries.set(handle, {
					kind,
					entry: {
						...entry,
						execution
					},
					digest: snapshotContentDigest(result, raw_result, execution)
				});
			}
			return handle;
		};
		snapshotFileHeaderSchema = z.object({
			target: targetSchema,
			binding: bindingSchema,
			evidence_bundle: z.unknown()
		});
		parsePreparedAnalysisSnapshot = (input, entries, workflowEntries) => {
			const header = snapshotFileHeaderSchema.parse(input);
			const bundle = parseImmutableEvidenceBundle(header.evidence_bundle);
			const providerRows = entries.map((handle) => {
				const row = preparedEntries.get(handle);
				if (row?.kind !== "provider") throw new TypeError("Analysis snapshot entry was not parsed in this realm");
				return row;
			});
			const workflowRows = workflowEntries.map((handle) => {
				const row = preparedEntries.get(handle);
				if (row?.kind !== "workflow") throw new TypeError("Analysis snapshot workflow entry was not parsed in this realm");
				return row;
			});
			const restored = sealSnapshot(restoreSnapshot(header, bundle, providerRows, workflowRows));
			for (const handle of [...entries, ...workflowEntries]) preparedEntries.delete(handle);
			return restored;
		};
		contentDigest = (value) => {
			const steps = canonicalJsonDigestSteps(value);
			let step = steps.next();
			while (!step.done) step = steps.next();
			return step.value;
		};
		snapshotContentDigest = (result, rawResult, execution) => {
			const metadata = jsonObjectSchema.parse({
				limitations: execution.limitations,
				locations: execution.locations,
				subject: execution.subject === null ? null : {
					local_path: execution.subject.path,
					sha256: execution.subject.sha256,
					format: execution.subject.format,
					architecture: execution.subject.architecture
				},
				relationship_coverage: execution.relationship_coverage
			});
			return contentDigest({
				...metadata,
				normalized_result: result,
				raw_result: rawResult
			});
		};
		evidenceContentDigest = (evidence) => {
			return contentDigest({
				...jsonObjectSchema.parse(evidenceContentMetadata(evidence)),
				normalized_result: evidence.normalized_result,
				raw_result: evidence.raw_result
			});
		};
		snapshotExecutionProjection = (execution, provider) => entrySchema.shape.execution.parse({
			result: execution.result,
			raw_result: execution.rawResult,
			provider,
			limitations: execution.limitations,
			relationship_coverage: execution.relationshipCoverage ?? null,
			locations: execution.locations,
			subject: execution.subject === null ? null : {
				...execution.subject,
				architecture: execution.subject.architecture ?? null
			}
		});
		canonicalJson = (value) => {
			const json = jsonValueSchema.parse(value);
			const encoded = canonicalize(json);
			if (encoded === undefined) throw new TypeError("RFC 8785 canonicalization rejected snapshot data");
			return encoded;
		};
		snapshotTarget = (target) => target.format === "raw-binary" ? {
			sha256: target.sha256,
			kind: target.kind,
			architecture: target.architecture,
			format: target.format,
			entry_point: target.entryPoint
		} : target.format === "gamecube-dol" ? {
			sha256: target.sha256,
			kind: target.kind,
			architecture: target.architecture,
			format: target.format,
			entry_point: target.entryPoint
		} : target.format === "esp-flash-image" ? {
			sha256: target.sha256,
			kind: target.kind,
			architecture: null,
			format: target.format,
			flash_offset: target.espFlash.flashOffset,
			partition_table_offset: target.espFlash.partitionTableOffset
		} : {
			sha256: target.sha256,
			kind: target.kind,
			architecture: target.architecture ?? null,
			format: target.format
		};
		snapshotBinding = (profile) => bindingSchema.parse({
			provider: profile.provider,
			analysis_profile: profile
		});
		snapshotMatchesTarget = (snapshot, target) => snapshot.sha256 === target.sha256 && snapshot.kind === target.kind && snapshot.format === target.format && snapshot.architecture === (target.architecture ?? null) && (snapshot.format !== "raw-binary" || target.format === "raw-binary" && snapshot.entry_point === target.entryPoint) && (snapshot.format !== "gamecube-dol" || target.format === "gamecube-dol" && snapshot.entry_point === target.entryPoint) && (snapshot.format !== "esp-flash-image" || target.format === "esp-flash-image" && snapshot.flash_offset === target.espFlash.flashOffset && snapshot.partition_table_offset === target.espFlash.partitionTableOffset);
		snapshotMatchesProfile = (binding, profile) => committedProvidersEqual(binding.provider, profile.provider) && analysisProfilesEqual(binding.analysis_profile, profile);
		snapshotBindingMismatch = (snapshot, target, profile) => {
			const targetMatches = snapshotMatchesTarget(snapshot.target, target);
			const profileMatches = profile !== undefined && snapshotMatchesProfile(snapshot.binding, profile);
			if (targetMatches && profileMatches) return undefined;
			return {
				...targetMatches ? {} : { target: {
					snapshot: { ...snapshot.target },
					selected: snapshotTarget(target)
				} },
				...profile === undefined ? { profile_comparison: "not_compared" } : {
					...committedProvidersEqual(snapshot.binding.provider, profile.provider) ? {} : { provider: {
						snapshot: { ...snapshot.binding.provider },
						selected: { ...profile.provider }
					} },
					...profileMatches ? {} : { profile_digest: {
						snapshot: snapshot.binding.analysis_profile.digest,
						selected: profile.digest
					} }
				}
			};
		};
		snapshotEvidenceForQuery = (snapshot, query) => {
			const { target, bindingProfile, operation, parameters, provider, evidenceProfile } = query;
			if (snapshotBindingMismatch(snapshot, target, bindingProfile) !== undefined) return undefined;
			const encodedParameters = canonicalJson(parameters);
			const queryId = analysisQueryId(snapshot.target, snapshot.binding, operation, parameters);
			const entry = snapshot.entries.find((candidate) => candidate.query_id === queryId);
			const workflowEntry = snapshot.workflow_entries.find((candidate) => candidate.query_id === queryId);
			if (entry === undefined && workflowEntry === undefined) return undefined;
			let evidence;
			for (const record of snapshot.evidence_bundle.records) {
				if (!(record.subject?.digest.sha256 === target.sha256 && record.operation === operation && committedProvidersEqual(record.provider, provider) && record.analysis_profile !== null && analysisProfilesEqual(record.analysis_profile, evidenceProfile) && canonicalJson(record.parameters) === encodedParameters && (entry !== undefined && evidenceMatchesEntry(record, entry, snapshot) || workflowEntry !== undefined && evidenceMatchesWorkflowEntry(record, workflowEntry, snapshot)))) continue;
				if (evidence !== undefined && evidence.evidence_id !== record.evidence_id) return undefined;
				evidence = record;
			}
			return evidence === undefined ? undefined : rebindEvidenceToTargetPath(evidence, target);
		};
		createAnalysisSnapshotWorkflowEntry = (input) => {
			const { target, binding, operation, parameters, execution } = input;
			if (!committedProvidersEqual(execution.provider, execution.analysisProfile.provider)) throw new TypeError("Workflow snapshot execution provider does not match its profile");
			return {
				query_id: analysisQueryId(target, binding, operation, parameters),
				operation,
				parameters: jsonObjectSchema.parse(parameters),
				execution: {
					...snapshotExecutionProjection(execution, execution.analysisProfile.provider),
					analysis_profile: analysisProfileSchema.parse(execution.analysisProfile)
				}
			};
		};
		evidenceMatchesEntry = (evidence, entry, snapshot) => isCorrespondingEvidence(evidence, snapshot) && compositeKey([evidenceQueryKey(evidence), evidenceContentDigest(evidence)]) === entryEvidenceKey(entry, snapshot.binding);
		analysisQueryId = (target, binding, operation, parameters) => `query_${createHash("sha256").update(canonicalJson({
			target,
			binding,
			operation,
			parameters
		})).digest("hex")}`;
		createAnalysisSnapshotEntry = (input) => {
			const { target, binding, operation, parameters, execution } = input;
			if (execution.analysisProfile === undefined || !snapshotMatchesProfile(binding, execution.analysisProfile) || !committedProvidersEqual(execution.provider, binding.provider)) throw new TypeError("Snapshot execution does not match its provider/profile binding");
			return {
				query_id: analysisQueryId(target, binding, operation, parameters),
				operation,
				parameters: jsonObjectSchema.parse(parameters),
				execution: snapshotExecutionProjection(execution, binding.provider)
			};
		};
		validatedSnapshots = new WeakMap();
		parseAnalysisSnapshot = (input) => authenticateSnapshot(input).parsed;
		authenticateSnapshot = (input) => {
			if (typeof input === "object" && input !== null) {
				const owned = validatedSnapshots.get(input);
				if (owned !== undefined) return {
					parsed: owned,
					restored: owned
				};
			}
			const parsed = analysisSnapshotSchema.parse(input);
			const restored = restoreSnapshot(parsed, parseEvidenceBundle(parsed.evidence_bundle), parsed.entries.map((entry) => ({
				kind: "provider",
				entry,
				digest: snapshotContentDigest(entry.execution.result, entry.execution.raw_result, entry.execution)
			})), parsed.workflow_entries.map((entry) => ({
				kind: "workflow",
				entry,
				digest: snapshotContentDigest(entry.execution.result, entry.execution.raw_result, entry.execution)
			})));
			return {
				parsed,
				restored
			};
		};
		immutableAnalysisSnapshot = (input) => sealSnapshot(authenticateSnapshot(input).restored);
		sealSnapshot = (snapshot) => {
			for (const entry of [...snapshot.entries, ...snapshot.workflow_entries]) {
				freezeJsonSnapshot(entry.execution.result);
				freezeJsonSnapshot(entry.execution.raw_result);
			}
			freezeJsonSnapshot(snapshot);
			validatedSnapshots.set(snapshot, snapshot);
			return snapshot;
		};
		restoreSnapshot = (header, bundle, providerRows, workflowRows) => {
			const scopedEvidence = evidenceBundleForTarget(bundle, header.target.sha256);
			if (scopedEvidence.records.length !== bundle.records.length || scopedEvidence.unknowns.length !== bundle.unknowns.length) throw new TypeError("Analysis snapshot evidence contains records for another target");
			if (!hasCanonicalQueryOrder(providerRows.map(({ entry }) => entry))) throw new TypeError("Analysis snapshot entries are not canonical");
			if (!hasCanonicalQueryOrder(workflowRows.map(({ entry }) => entry))) throw new TypeError("Analysis snapshot workflow entries are not canonical");
			const ids = new Set();
			const corresponding = new Set();
			const matching = new Map();
			for (const evidence of bundle.records) {
				if (evidence.predicate_type !== "rea.analysis" || evidence.authority !== "shipped-artifact" || evidence.subject?.digest.sha256 !== header.target.sha256 || evidence.analysis_profile === null || evidence.confidence !== "observed" && evidence.confidence !== "derived") continue;
				if (evidence.confidence === "observed" && !isCorrespondingEvidence(evidence, header)) continue;
				const query = compositeKey([evidence.confidence, evidenceQueryKey(evidence)]);
				corresponding.add(query);
				matching.set(compositeKey([query, evidenceContentDigest(evidence)]), evidence);
			}
			const find = (query, digest, label, operation) => {
				const evidence = matching.get(compositeKey([query, digest]));
				if (evidence !== undefined) return evidence;
				throw new TypeError(corresponding.has(query) ? `Analysis snapshot ${label} ${operation} differs from its Evidence record` : `Analysis snapshot ${label} ${operation} has no profile-bound Evidence record`);
			};
			const checkId = (entry, workflow) => {
				const expected = analysisQueryId(header.target, header.binding, entry.operation, entry.parameters);
				if (entry.query_id !== expected) throw new TypeError(workflow ? "Analysis snapshot workflow query identifier does not match" : "Analysis snapshot query identifier does not match");
				if (ids.has(entry.query_id)) throw new TypeError("Analysis snapshot contains duplicate queries");
				ids.add(entry.query_id);
			};
			const entries = providerRows.map(({ entry, digest }) => {
				if (!committedProvidersEqual(entry.execution.provider, header.binding.provider)) throw new TypeError("Analysis snapshot entry provider does not match");
				checkId(entry, false);
				const evidence = find(compositeKey(["observed", entryQueryKey(entry, header.binding)]), digest, "entry", entry.operation);
				return {
					...entry,
					execution: {
						...entry.execution,
						result: evidence.normalized_result,
						raw_result: evidence.raw_result
					}
				};
			});
			const workflow_entries = workflowRows.map(({ entry, digest }) => {
				const provider = entry.execution.analysis_profile.provider;
				if (!committedProvidersEqual(entry.execution.provider, provider)) throw new TypeError("Analysis snapshot workflow entry provider does not match its profile");
				checkId(entry, true);
				const evidence = find(compositeKey(["derived", workflowEntryQueryKey(entry)]), digest, "workflow entry", entry.operation);
				return {
					...entry,
					execution: {
						...entry.execution,
						result: evidence.normalized_result,
						raw_result: evidence.raw_result
					}
				};
			});
			return {
				target: header.target,
				binding: header.binding,
				entries,
				workflow_entries,
				evidence_bundle: bundle
			};
		};
		hasCanonicalQueryOrder = (entries) => {
			let previous;
			for (const { query_id: queryId } of entries) {
				if (previous !== undefined && compareUnicodeCodePoints(previous, queryId) > 0) return false;
				previous = queryId;
			}
			return true;
		};
		isCorrespondingEvidence = (evidence, snapshot) => evidence.predicate_type === "rea.analysis" && evidence.confidence === "observed" && evidence.authority === "shipped-artifact" && evidence.subject?.digest.sha256 === snapshot.target.sha256 && evidence.analysis_profile !== null && analysisProfilesEqual(evidence.analysis_profile, snapshot.binding.analysis_profile);
		evidenceQueryKey = (evidence) => contentDigest({
			operation: evidence.operation,
			parameters: evidence.parameters,
			provider: evidence.provider,
			analysis_profile: evidence.analysis_profile
		});
		entryQueryKey = (entry, binding) => contentDigest({
			operation: entry.operation,
			parameters: entry.parameters,
			provider: entry.execution.provider,
			analysis_profile: binding.analysis_profile
		});
		entryEvidenceKey = (entry, binding) => compositeKey([entryQueryKey(entry, binding), snapshotContentDigest(entry.execution.result, entry.execution.raw_result, entry.execution)]);
		workflowEntryQueryKey = (entry) => contentDigest({
			operation: entry.operation,
			parameters: entry.parameters,
			provider: entry.execution.provider,
			analysis_profile: entry.execution.analysis_profile
		});
		workflowEntryEvidenceKey = (entry) => compositeKey([workflowEntryQueryKey(entry), snapshotContentDigest(entry.execution.result, entry.execution.raw_result, entry.execution)]);
		isWorkflowEvidence = (evidence, snapshot, entry) => evidence.predicate_type === "rea.analysis" && evidence.confidence === "derived" && evidence.authority === "shipped-artifact" && evidence.subject?.digest.sha256 === snapshot.target.sha256 && evidence.analysis_profile !== null && analysisProfilesEqual(evidence.analysis_profile, entry.execution.analysis_profile) && committedProvidersEqual(evidence.provider, entry.execution.provider);
		evidenceMatchesWorkflowEntry = (evidence, entry, snapshot) => isWorkflowEvidence(evidence, snapshot, entry) && compositeKey([evidenceQueryKey(evidence), evidenceContentDigest(evidence)]) === workflowEntryEvidenceKey(entry);
		evidenceContentMetadata = (evidence) => {
			return {
				limitations: evidence.limitations,
				relationship_coverage: evidence.relationship_coverage,
				locations: evidence.locations,
				subject: evidence.subject === null ? null : {
					local_path: evidence.subject.local_path,
					sha256: evidence.subject.digest.sha256,
					format: evidence.subject.format,
					architecture: evidence.subject.architecture
				}
			};
		};
		serializeAnalysisSnapshot = (snapshot) => `${canonicalJson(parseAnalysisSnapshot(snapshot))}\n`;
	})))();
}

//#endregion
//#region dist/application/binary/AnalysisSnapshotReplayBinding.js
var snapshotReplayBinding;
function init_AnalysisSnapshotReplayBinding() {
	return (init_AnalysisSnapshotReplayBinding = __esmMin((() => {
		snapshotReplayBinding = (evidence, records) => {
			if (evidence.evidence_links.length === 0) return { evidenceId: evidence.evidence_id };
			const sources = [];
			for (const id of evidence.evidence_links) {
				const source = records.get(id);
				if (source === undefined) return null;
				sources.push(source);
			}
			return {
				evidenceId: evidence.evidence_id,
				sourceEvidence: Object.freeze(sources)
			};
		};
	})))();
}

//#endregion
//#region dist/application/binary/AnalysisSnapshotCache.js
var RELATIONSHIP_OPERATIONS, RESOURCE_SCOPED_OPERATIONS, STATEFUL_OPERATIONS, CURSOR_DEFAULT_OPERATIONS, DOCUMENT_SCOPED_OPERATIONS, SNAPSHOT_CACHE_ENTRY_CEILING, replayDocumentSelected, DOCUMENTLESS_SOURCE_EVIDENCE_OPERATIONS, isSourceEvidenceRetainable, isSnapshotCacheable, requiresNativeSourceAdmissionBeforeReplay, SNAPSHOT_REPLAY_LIMITATION, AnalysisSnapshotCache;
function init_AnalysisSnapshotCache() {
	return (init_AnalysisSnapshotCache = __esmMin((() => {
		init_evidenceErrors();
		init_configurationErrors();
		init_evidence();
		init_result();
		init_analysisSnapshot();
		init_officialToolContracts();
		init_unicodeCodePointOrder();
		init_AnalysisSnapshotReplayBinding();
		RELATIONSHIP_OPERATIONS = new Set(["procedure_callers", "procedure_callees"]);
		RESOURCE_SCOPED_OPERATIONS = new Set([
			"decode_interface_builder",
			"inspect_asset_catalog",
			"inspect_keyed_archive",
			"trace_dylib_resolution"
		]);
		STATEFUL_OPERATIONS = new Set([
			"health",
			"current_address",
			"current_procedure",
			"current_document",
			"goto_address",
			"list_documents"
		]);
		CURSOR_DEFAULT_OPERATIONS = new Set([
			"address_name",
			"comment",
			"inline_comment",
			"next_address",
			"prev_address",
			"xrefs"
		]);
		DOCUMENT_SCOPED_OPERATIONS = new Set(OFFICIAL_TOOL_CONTRACTS.map(({ name }) => name).filter((name) => name !== "current_document" && name !== "list_documents"));
		SNAPSHOT_CACHE_ENTRY_CEILING = 1e4;
		replayDocumentSelected = (operation, parameters) => !DOCUMENT_SCOPED_OPERATIONS.has(operation) || typeof parameters.document === "string";
		DOCUMENTLESS_SOURCE_EVIDENCE_OPERATIONS = new Set(["procedure_callers", "procedure_callees"]);
		isSourceEvidenceRetainable = (operation, descriptor, parameters) => !STATEFUL_OPERATIONS.has(operation) && !RESOURCE_SCOPED_OPERATIONS.has(operation) && (!DOCUMENT_SCOPED_OPERATIONS.has(operation) || typeof parameters.document === "string" || DOCUMENTLESS_SOURCE_EVIDENCE_OPERATIONS.has(operation)) && (!CURSOR_DEFAULT_OPERATIONS.has(operation) || typeof parameters.address === "string") && descriptor?.effects.mutatesArtifact === false && (descriptor.cachePolicy === "snapshot" || descriptor.effects.mayWriteFilesystem === false) && descriptor.effects.changesPermissions === false;
		isSnapshotCacheable = (operation, descriptor, parameters) => isSourceEvidenceRetainable(operation, descriptor, parameters) && replayDocumentSelected(operation, parameters) && descriptor.cachePolicy !== "live";
		requiresNativeSourceAdmissionBeforeReplay = (providerId) => process.platform === "win32" && providerId === "ghidra";
		SNAPSHOT_REPLAY_LIMITATION = "Loaded from a local REA analysis snapshot; this call did not re-run the provider.";
		AnalysisSnapshotCache = class {
			#entries = new Map();
			#replayBindings = new Map();
			#workflowEntries = new Map();
			#target;
			#binding;
			/** Whether staged entries belong to the supplied target and profile. */
			matches(target, profile) {
				return this.mismatch(target, profile) === undefined;
			}
			/** Explain staged mismatch without treating missing binding facts as absent. */
			mismatch(target, profile) {
				if (this.#target === undefined && this.#binding === undefined) return undefined;
				if (this.#target === undefined || this.#binding === undefined) return { staged_binding: "incomplete" };
				return snapshotBindingMismatch({
					target: this.#target,
					binding: this.#binding
				}, target, profile);
			}
			/** Replace cache state when the target or selected profile changes. */
			select(target, profile) {
				if (!this.matches(target, profile)) this.#clearEntries();
				this.#target = snapshotTarget(target);
				this.#binding = snapshotBinding(profile);
			}
			/** Merge already-validated entries and return the new-entry count. */
			stage(snapshot) {
				snapshot = immutableAnalysisSnapshot(snapshot);
				if (this.#target !== undefined && JSON.stringify(this.#target) !== JSON.stringify(snapshot.target) || this.#binding !== undefined && !snapshotMatchesProfile(this.#binding, snapshot.binding.analysis_profile)) this.#clearEntries();
				this.#target = structuredClone(snapshot.target);
				this.#binding = structuredClone(snapshot.binding);
				let imported = 0;
				const stagedQueryIds = new Set();
				for (const entry of snapshot.entries) {
					if (!this.#entries.has(entry.query_id) && !this.#hasCapacity()) continue;
					if (!this.#entries.has(entry.query_id)) imported += 1;
					this.#entries.set(entry.query_id, entry);
					stagedQueryIds.add(entry.query_id);
					this.#replayBindings.delete(entry.query_id);
				}
				const evidenceByQuery = new Map();
				const records = new Map(snapshot.evidence_bundle.records.map((record) => [record.evidence_id, record]));
				const ambiguous = new Set();
				for (const evidence of snapshot.evidence_bundle.records) {
					const queryId = analysisQueryId(snapshot.target, snapshot.binding, evidence.operation, evidence.parameters);
					if (!stagedQueryIds.has(queryId)) continue;
					const entry = this.#entries.get(queryId);
					if (entry === undefined || !evidenceMatchesEntry(evidence, entry, snapshot)) continue;
					const previous = evidenceByQuery.get(queryId);
					if (previous !== undefined && previous.evidence_id !== evidence.evidence_id) ambiguous.add(queryId);
					else evidenceByQuery.set(queryId, evidence);
				}
				for (const [queryId, evidence] of evidenceByQuery) {
					this.#replayBindings.set(queryId, ambiguous.has(queryId) ? null : snapshotReplayBinding(evidence, records));
				}
				for (const entry of snapshot.workflow_entries) {
					if (!this.#workflowEntries.has(entry.query_id) && !this.#hasCapacity()) continue;
					if (!this.#workflowEntries.has(entry.query_id)) imported += 1;
					this.#workflowEntries.set(entry.query_id, entry);
				}
				return imported;
			}
			/** Refresh subject bindings backed by replaced authenticated metadata. */
			refreshEvidenceMetadata(replacements) {
				if (replacements.length === 0 || this.#target === undefined || this.#binding === undefined) return;
				const currentRecords = new Map(replacements.map(({ current }) => [current.evidence_id, current]));
				for (const [queryId, binding] of this.#replayBindings) {
					if (binding === null || binding.sourceEvidence === undefined) continue;
					const sources = binding.sourceEvidence;
					if (!sources.some((source) => currentRecords.has(source.evidence_id))) continue;
					this.#replayBindings.set(queryId, {
						evidenceId: binding.evidenceId,
						sourceEvidence: Object.freeze(sources.map((source) => currentRecords.get(source.evidence_id) ?? source))
					});
				}
				const header = {
					target: this.#target,
					binding: this.#binding
				};
				for (const { previous, current } of replacements) {
					if (current.subject === null || previous.subject?.local_path === current.subject.local_path) continue;
					const queryId = analysisQueryId(header.target, header.binding, previous.operation, previous.parameters);
					const entry = this.#entries.get(queryId);
					if (entry !== undefined && entry.execution.subject !== null && evidenceMatchesEntry(previous, entry, header)) this.#entries.set(queryId, {
						...entry,
						execution: {
							...entry.execution,
							subject: {
								...entry.execution.subject,
								path: current.subject.local_path
							}
						}
					});
					const workflow = this.#workflowEntries.get(queryId);
					if (workflow !== undefined && workflow.execution.subject !== null && evidenceMatchesWorkflowEntry(previous, workflow, header)) this.#workflowEntries.set(queryId, {
						...workflow,
						execution: {
							...workflow.execution,
							subject: {
								...workflow.execution.subject,
								path: current.subject.local_path
							}
						}
					});
				}
			}
			/** Build a complete snapshot for an active target. */
			export(target, profile, evidenceBundle) {
				if (target === undefined || profile === undefined) return err(new NoBinaryOpenError());
				try {
					const snapshotTargetIdentity = snapshotTarget(target);
					const binding = snapshotBinding(profile);
					const entries = [...this.#entries.values()].filter((entry) => entry.execution.subject?.sha256 === target.sha256).sort((left, right) => compareUnicodeCodePoints(left.query_id, right.query_id));
					const workflows = [...this.#workflowEntries.values()].filter((entry) => entry.execution.subject?.sha256 === target.sha256).sort((left, right) => compareUnicodeCodePoints(left.query_id, right.query_id));
					return ok(parseAnalysisSnapshot({
						target: snapshotTargetIdentity,
						binding,
						entries,
						workflow_entries: workflows,
						evidence_bundle: evidenceBundle
					}));
				} catch (cause) {
					return err(new EvidenceIntegrityError("Analysis snapshot validation failed", { cause }));
				}
			}
			/** Validate target identity, merge evidence atomically, then stage entries. */
			import(snapshot, active, mergeEvidence) {
				let validated;
				try {
					validated = immutableAnalysisSnapshot(snapshot);
				} catch (cause) {
					return err(new EvidenceIntegrityError("Analysis snapshot validation failed", { cause }));
				}
				if (active !== undefined) {
					const mismatch = snapshotBindingMismatch(validated, active.target, active.profile);
					if (mismatch !== undefined) return err(new AnalysisSnapshotMismatchError("Analysis snapshot target, provider, or analysis profile does not match the active binary", mismatch));
				}
				const importedEvidence = mergeEvidence(validated.evidence_bundle);
				return importedEvidence.ok ? ok(this.stage(validated)) : importedEvidence;
			}
			/** Return canonical entries for persistence. */
			entries() {
				return [...this.#entries.values()].sort((left, right) => compareUnicodeCodePoints(left.query_id, right.query_id)).map((entry) => structuredClone(entry));
			}
			/** Return canonical composed-workflow entries for persistence. */
			workflowEntries() {
				return [...this.#workflowEntries.values()].sort((left, right) => compareUnicodeCodePoints(left.query_id, right.query_id)).map((entry) => structuredClone(entry));
			}
			/** Record one exact derived workflow result unless the shared cache is full. */
			recordWorkflow(input) {
				this.select(input.target, input.profile);
				const queryId = analysisQueryId(snapshotTarget(input.target), snapshotBinding(input.profile), input.operation, input.parameters);
				if (!this.#workflowEntries.has(queryId) && !this.#hasCapacity()) return;
				const entry = createAnalysisSnapshotWorkflowEntry({
					target: snapshotTarget(input.target),
					binding: snapshotBinding(input.profile),
					operation: input.operation,
					parameters: input.parameters,
					execution: input.execution
				});
				this.#workflowEntries.set(entry.query_id, entry);
			}
			/** Replay an exact provider-specific query, marking its cached provenance. */
			lookup(target, profile, operation, parameters) {
				const queryId = analysisQueryId(snapshotTarget(target), snapshotBinding(profile), operation, parameters);
				const cached = this.#entries.get(queryId);
				if (cached === undefined) return undefined;
				const binding = this.#replayBindings.get(queryId);
				if (binding === null) return undefined;
				const cachedSubject = cached.execution.subject;
				const subject = cachedSubject == null ? null : rebindEvidenceSubjectTargetPath({
					path: cachedSubject.path,
					sha256: cachedSubject.sha256,
					format: cachedSubject.format,
					...cachedSubject.architecture === null ? {} : { architecture: cachedSubject.architecture }
				}, target);
				const execution = structuredClone({
					...binding === undefined ? {} : { evidenceId: binding.evidenceId },
					result: cached.execution.result,
					rawResult: cached.execution.raw_result,
					provider: cached.execution.provider,
					analysisProfile: structuredClone(profile),
					limitations: [...cached.execution.limitations, SNAPSHOT_REPLAY_LIMITATION],
					...cached.execution.relationship_coverage === null && RELATIONSHIP_OPERATIONS.has(operation) ? { relationshipCoverage: {
						status: "unknown",
						reason: "Snapshot entry does not report relationship coverage."
					} } : cached.execution.relationship_coverage === null ? {} : { relationshipCoverage: cached.execution.relationship_coverage },
					locations: cached.execution.locations,
					subject: subject ?? null
				});
				return binding?.sourceEvidence === undefined ? execution : {
					...execution,
					sourceEvidence: binding.sourceEvidence
				};
			}
			/** Record one successful immutable call unless the cache is full. */
			record(input) {
				const { target, profile, operation, parameters, execution } = input;
				this.select(target, profile);
				if (execution.referencesTruncated === true) return;
				if ((execution.sourceEvidence?.length ?? 0) > 0) return;
				const queryId = analysisQueryId(snapshotTarget(target), snapshotBinding(profile), operation, parameters);
				if (!this.#entries.has(queryId) && !this.#hasCapacity()) return;
				const entry = createAnalysisSnapshotEntry({
					target: snapshotTarget(target),
					binding: snapshotBinding(profile),
					operation,
					parameters,
					execution: {
						...execution,
						subject: execution.subject === undefined ? {
							path: target.path,
							sha256: target.sha256,
							format: target.format,
							...target.architecture === undefined ? {} : { architecture: target.architecture }
						} : execution.subject
					}
				});
				this.#entries.set(entry.query_id, entry);
				if (execution.evidenceId === undefined) this.#replayBindings.delete(entry.query_id);
				else this.#replayBindings.set(entry.query_id, { evidenceId: execution.evidenceId });
			}
			/** Forget all target-bound entries. */
			clear() {
				this.#clearEntries();
				this.#target = undefined;
				this.#binding = undefined;
			}
			#clearEntries() {
				this.#entries.clear();
				this.#replayBindings.clear();
				this.#workflowEntries.clear();
			}
			#hasCapacity() {
				return this.#entries.size + this.#workflowEntries.size < SNAPSHOT_CACHE_ENTRY_CEILING;
			}
		};
	})))();
}

//#endregion
//#region dist/application/binary/ProfilelessNativeWorkflowSnapshot.js
var profilelessNativeDispatchProfile, profilelessSnapshotMismatch, hasOnlyProfilelessNativeDispatchEntries;
function init_ProfilelessNativeWorkflowSnapshot() {
	return (init_ProfilelessNativeWorkflowSnapshot = __esmMin((() => {
		init_analysisProfile();
		init_analysisSnapshot();
		init_WorkflowAnalysisProfile();
		profilelessNativeDispatchProfile = (route) => {
			const descriptor = route.capabilities.get("inspect_native_dispatch_metadata");
			const profile = descriptor?.analysisProfile;
			if (descriptor === undefined || descriptor.operation !== "inspect_native_dispatch_metadata" || !descriptor.available || descriptor.provider.id !== "native-macos" || profile === undefined || profile.provider.id !== descriptor.provider.id || profile.provider.name !== descriptor.provider.name || profile.provider.version.length === 0) return undefined;
			return structuredClone(profile);
		};
		profilelessSnapshotMismatch = (snapshot, target, profile) => {
			const mismatch = snapshotBindingMismatch(snapshot, target, profile);
			if (mismatch !== undefined) return mismatch;
			if (profile === undefined || snapshot.entries.length !== 0 || !hasOnlyProfilelessNativeDispatchEntries(snapshot.workflow_entries, profile)) return { workflow_scope: "incompatible" };
			return undefined;
		};
		hasOnlyProfilelessNativeDispatchEntries = (entries, profile) => entries.length > 0 && entries.every((entry) => entry.operation === "inspect_native_dispatch_metadata" && analysisProfilesEqual(entry.execution.analysis_profile, workflowAnalysisProfile(profile, entry.operation)));
	})))();
}

//#endregion
export { snapshotTarget as _, AnalysisSnapshotCache as a, routeProviderIdentity as b, isSourceEvidenceRetainable as c, parsePreparedAnalysisSnapshot as d, prepareSnapshotEntry as f, snapshotMatchesTarget as g, snapshotEvidenceForQuery as h, profilelessSnapshotMismatch as i, requiresNativeSourceAdmissionBeforeReplay as l, snapshotBindingMismatch as m, init_ProfilelessNativeWorkflowSnapshot as n, init_AnalysisSnapshotCache as o, serializeAnalysisSnapshot as p, profilelessNativeDispatchProfile as r, isSnapshotCacheable as s, hasOnlyProfilelessNativeDispatchEntries as t, init_analysisSnapshot as u, init_SessionProviderPolicy as v, routeAllowsSnapshotReplay as y };