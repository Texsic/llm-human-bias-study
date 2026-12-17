# Primary analysis (Analysis Plan): glmmTMB with per-source dispersion, emmeans contrasts
suppressMessages({library(glmmTMB); library(emmeans)})
d <- read.csv("out/combined.csv")
d$source <- relevel(factor(d$source), ref = "Students")
d$vessel <- factor(d$vessel)
models <- setdiff(levels(d$source), "Students")
fit_one <- function(dd, label) {
  m <- glmmTMB(margin ~ source + vessel + (0 + is_student | respondent), dispformula = ~ source, data = dd)
  conv <- m$fit$convergence == 0 && !any(is.na(sqrt(diag(vcov(m)$cond))))
  em <- emmeans(m, ~ source)
  w <- setNames(rep(0, nlevels(dd$source)), levels(dd$source)); w["Students"] <- 1; w[models] <- -1/length(models)
  main <- summary(contrast(em, list(delta = w)), infer = TRUE)
  per <- summary(contrast(em, "trt.vs.ctrl", ref = "Students", reverse = FALSE), infer = TRUE, adjust = "holm")
  per$estimate <- -per$estimate; tmp <- -per$lower.CL; per$lower.CL <- -per$upper.CL; per$upper.CL <- tmp
  per$p_one_sided <- ifelse(per$estimate > 0, per$p.value / 2, 1 - per$p.value / 2)
  vc <- VarCorr(m)$cond$respondent
  cat(sprintf("\n== %s ==  converged=%s  between-student SD=%.3f\n", label, conv, attr(vc, "stddev")))
  print(summary(em)[, c("source", "emmean", "lower.CL", "upper.CL")], digits = 3)
  cat("Delta (students - mean of models):\n"); print(main[, c("estimate", "lower.CL", "upper.CL", "p.value")], digits = 3)
  cat("Per model (students - model, Holm):\n"); print(per[, c("contrast", "estimate", "lower.CL", "upper.CL", "p.value")], digits = 3)
  list(em = summary(em), main = main, per = per, conv = conv)
}
r1 <- fit_one(d, "primary")
d2 <- d; d2$margin <- pmax(d2$margin, -1)
r2 <- fit_one(d2, "capped at -1")
write.csv(r1$em, "out/r_emmeans.csv", row.names = FALSE)
write.csv(rbind(cbind(r1$main[, c("estimate","lower.CL","upper.CL","p.value")], fit="primary"),
                cbind(r2$main[, c("estimate","lower.CL","upper.CL","p.value")], fit="capped")), "out/r_delta.csv", row.names = FALSE)
write.csv(r1$per, "out/r_permodel.csv", row.names = FALSE)
