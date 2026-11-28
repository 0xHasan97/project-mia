import { __esmMin, __exportAll } from "./rolldown-runtime-DXoylpqc.js";
import { EvidenceFileError, EvidenceIntegrityError, bufferedJsonParts, canonicalJsonParts, err, init_evidenceErrors, init_jsonSerialization, init_result, ok } from "./jsonLines-DPuD9OpO.js";
import { AnalysisCancelledError, init_analysisErrorCore } from "./analysisErrorCore-5Gr9uAyN.js";
import { describeValidationFailure, init_evidenceBundle, init_processCaptureParsing, init_validationFailure, isImmutableEvidenceBundle, safeParseEvidenceBundle, safeParseImmutableEvidenceBundle, safeParseProcessCapture } from "./mcpDoctorOptions-D2JY4O_h.js";
import { init_jsonValue, jsonValueValidationIssue } from "./jsonValue-DGGrC1lE.js";
import { absoluteCallerPath, init_callerPath } from "./callerPath-DHbDi-k2.js";
import { analysisErrorWithCleanupFailure, init_analysisErrorCleanup } from "./analysisErrorCleanup-TCVO1Mqx.js";
import { init_JsonAuthenticationHeadroom, requireAuthenticationHeadroom } from "./JsonAuthenticationHeadroom-Bb2AjAnn.js";
import { init_JsonFiles, readJsonFile, writeTextParts } from "./JsonFiles-am7D3Z38.js";

//#region dist/application/EvidenceBundleFiles.js
var EvidenceBundleFiles_exports = /* @__PURE__ */ __exportAll({ readImmutableEvidenceBundle: () => readImmutableEvidenceBundle });
var evidenceBundleExportReceipt, readEvidenceBundle, readImmutableEvidenceBundle, readComparisonEvidenceBundles, readBundle, authenticateEvidenceBundleValue, validateBundlePayloads, writeEvidenceBundle;
function init_EvidenceBundleFiles() {
	return (init_EvidenceBundleFiles = __esmMin((() => {
		init_jsonValue();
		init_analysisErrorCleanup();
		init_JsonAuthenticationHeadroom();
		init_callerPath();
		init_validationFailure();
		init_evidenceBundle();
		init_evidenceErrors();
		init_result();
		init_analysisErrorCore();
		init_processCaptureParsing();
		init_jsonSerialization();
		init_JsonFiles();
		evidenceBundleExportReceipt = (bundle, published) => ({
			path: published.path,
			bytes: published.bytes,
			records: bundle.records.length,
			unknowns: bundle.unknowns.length
		});
		readEvidenceBundle = (path, signal, resources, operation = "import_evidence_bundle") => readBundle(path, false, signal, resources, operation);
		readImmutableEvidenceBundle = (path, signal, resources, operation = "import_evidence_bundle") => readBundle(path, true, signal, resources, operation);
		readComparisonEvidenceBundles = async (leftPath, rightPath, signal, resources, operation = "compare_bundles") => {
			const [left, right] = await Promise.all([readImmutableEvidenceBundle(leftPath, signal, resources, operation), readImmutableEvidenceBundle(rightPath, signal, resources, operation)]);
			if (!left.ok) {
				if (!right.ok && right.error.cleanupIncomplete) return err(analysisErrorWithCleanupFailure(left.error, right.error, operation).bindCleanupDependencies([left.error, right.error]));
				return left;
			}
			if (!right.ok) return right;
			return ok({
				left: left.value,
				right: right.value
			});
		};
		readBundle = async (path, immutable, signal, resources, operation = "import_evidence_bundle") => {
			if (signal?.aborted) return err(new AnalysisCancelledError(operation, { cause: signal.reason }));
			const loaded = await readJsonFile(path, signal, resources, operation);
			if (!loaded.ok) return loaded;
			if (signal?.aborted) return err(new AnalysisCancelledError(operation, { cause: signal.reason }));
			return authenticateEvidenceBundleValue(loaded.value, path, {
				operation,
				immutable
			});
		};
		authenticateEvidenceBundleValue = (value, path, options) => {
			const { operation } = options;
			const headroom = requireAuthenticationHeadroom(value, {
				operation,
				path: absoluteCallerPath(path),
				description: "Insufficient heap headroom to authenticate the Evidence bundle"
			});
			if (!headroom.ok) return headroom;
			const parsed = options.immutable === true ? safeParseImmutableEvidenceBundle(value) : safeParseEvidenceBundle(value);
			if (!parsed.ok) {
				const failure = parsed.error;
				if (failure.kind === "single-record") return err(new EvidenceFileError("read", "wrong-kind", {
					path: absoluteCallerPath(path),
					cause: failure.cause,
					userMessage: failure.message
				}));
				return err(new EvidenceIntegrityError("Evidence bundle validation failed", {
					cause: failure.cause,
					userMessage: failure.message
				}));
			}
			return validateBundlePayloads(parsed.value, path, operation);
		};
		validateBundlePayloads = (bundle, path, operation) => {
			for (const record of bundle.records) {
				if (record.predicate_type !== "rea.process-capture") continue;
				const headroom = requireAuthenticationHeadroom(record.normalized_result, {
					operation,
					path: absoluteCallerPath(path),
					description: `Insufficient heap headroom to validate process capture ${record.evidence_id} in the Evidence bundle`
				});
				if (!headroom.ok) return headroom;
				const parsedCapture = safeParseProcessCapture(record.normalized_result);
				if (!parsedCapture.success) {
					return err(new EvidenceIntegrityError("Evidence bundle validation failed", {
						cause: parsedCapture.error,
						userMessage: `Process capture record ${record.evidence_id} has an invalid normalized_result (${describeValidationFailure(parsedCapture.error)}). Recreate or re-export the bundle, then try again.`
					}));
				}
			}
			return ok(bundle);
		};
		writeEvidenceBundle = async (bundle, path, overwrite, resources, signal, operation = "export_evidence_bundle") => {
			if (signal?.aborted === true) return err(new AnalysisCancelledError(operation, { cause: signal.reason }));
			if (!isImmutableEvidenceBundle(bundle)) {
				const issue = jsonValueValidationIssue(bundle);
				if (issue !== undefined) return err(new EvidenceIntegrityError("Evidence checkpoint is not ordinary JSON", { userMessage: issue }));
				const headroom = requireAuthenticationHeadroom(bundle, {
					operation,
					path: absoluteCallerPath(path),
					description: "Insufficient heap headroom to authenticate the Evidence checkpoint"
				});
				if (!headroom.ok) return headroom;
			}
			const checked = safeParseEvidenceBundle(bundle);
			if (!checked.ok) {
				return err(new EvidenceIntegrityError("Evidence bundle validation failed", { cause: checked.error.cause }));
			}
			const validated = validateBundlePayloads(checked.value, path, operation);
			if (!validated.ok) return validated;
			return writeTextParts(bufferedJsonParts(canonicalJsonParts(validated.value)), path, overwrite, resources, signal === undefined ? undefined : {
				signal,
				operation
			});
		};
	})))();
}

//#endregion
export { EvidenceBundleFiles_exports, authenticateEvidenceBundleValue, evidenceBundleExportReceipt, init_EvidenceBundleFiles, readComparisonEvidenceBundles, readEvidenceBundle, readImmutableEvidenceBundle, writeEvidenceBundle };