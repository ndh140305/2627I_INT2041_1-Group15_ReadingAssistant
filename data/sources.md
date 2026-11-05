# Nguồn dữ liệu (data/sources.md)

> 8 tài liệu nguồn, PDF gốc tải từ arXiv (open access) vào `data/raw/`. Kiểm tra tự động bằng PyMuPDF: **tất cả một cột** (medwidth 0,62–0,86 ≥ 0,55) và trích được text. Tổng ~384 đoạn (ước lượng 8 trang đầu mỗi tài liệu). Chia train 6 / test 2 là **tạm**, cân bằng lại theo nhãn độ khó sau WP3.
>
> **License:** feed arXiv không kèm giấy phép cho 8 bài này; mặc định là arXiv perpetual non-exclusive. Cần mở trang abs xác nhận, ưu tiên CC BY khi gửi API. Ghi chú: đây là preprint mới (2026), phù hợp demo nội bộ; nếu cần công bố lại phải kiểm tra điều khoản.

| # | File | Tiêu đề | Tác giả | Năm | arXiv | License | Trang | Đoạn~ | Cột | Tập |
|---|---|---|---|---|---|---|---|---|---|---|
| doc01 | `doc01_arxiv_2611.05355.pdf` | Reading Why: Born-Measured Attention with Exact Word Evidence on Light and Qubits | Teerawat Tongloy, Jiraporn Pongsopa, Rangsan Jomtarak | 2026 | [link](https://arxiv.org/abs/2611.05355) | arXiv (xem abs) | 24 | 44 | 1 | train |
| doc02 | `doc02_arxiv_2611.05372.pdf` | PolicyIK: High-Precision Inverse Kinematics for Robot Arms with Reinforcement Learning | Yuhan Liu, Xinqi Liu, Zixuan Dong et al. | 2026 | [link](https://arxiv.org/abs/2611.05372) | arXiv (xem abs) | 29 | 58 | 1 | train |
| doc03 | `doc03_arxiv_2611.05374.pdf` | A Bayesian Optimized Biquad Filter-Burg Model for Real-Time EEG Phase Estimation | Ivan Martinez-Kay, Tatiana Kardashina, ShiNung Ching et al. | 2026 | [link](https://arxiv.org/abs/2611.05374) | arXiv (xem abs) | 24 | 49 | 1 | train |
| doc04 | `doc04_arxiv_2611.05128.pdf` | Do Ray-Traced Cities Make a Better Channel Prior for an Unseen Site? A Pre-Registered Study in Simulation, and a Test on Measured Channels that Reverses It | Krish Patel | 2026 | [link](https://arxiv.org/abs/2611.05128) | arXiv (xem abs) | 11 | 38 | 1 | test |
| doc05 | `doc05_arxiv_2611.05327.pdf` | Remap for ALE Hydrodynamics via Direct Interpolation and Constraint Optimization | Brendan Keith, Dohyun Kim, Boyan Lazarov et al. | 2026 | [link](https://arxiv.org/abs/2611.05327) | arXiv (xem abs) | 13 | 63 | 1 | test |
| doc06 | `doc06_arxiv_2611.05020.pdf` | ConvexAD: differentiable phase retrieval with geometric regularization for high-strain, low-signal Bragg coherent diffraction imaging | Matteo Masto, Ewen Bellec, Etienne Polack et al. | 2026 | [link](https://arxiv.org/abs/2611.05020) | arXiv (xem abs) | 21 | 28 | 1 | train |
| doc07 | `doc07_arxiv_2611.05358.pdf` | Suppressing Misaligned Behaviors in Language Models, Durably | Luxi He, Pengcheng Jiang, Jifan Zhang et al. | 2026 | [link](https://arxiv.org/abs/2611.05358) | arXiv (xem abs) | 31 | 61 | 1 | train |
| doc08 | `doc08_arxiv_2611.05368.pdf` | GUILD: Guided Iterative Data Collection for Imitation Learning | Shivin Dass, Kevin Nguyen, Rohan Yelandur et al. | 2026 | [link](https://arxiv.org/abs/2611.05368) | arXiv (xem abs) | 31 | 43 | 1 | train |

## Chi tiết

### doc01 — Reading Why: Born-Measured Attention with Exact Word Evidence on Light and Qubits
- File: `data/raw/doc01_arxiv_2611.05355.pdf`
- arXiv: https://arxiv.org/abs/2611.05355
- Tác giả: Teerawat Tongloy, Jiraporn Pongsopa, Rangsan Jomtarak
- Công bố: 2026-11-03
- License: arXiv perpetual (mặc định — xác nhận trên trang abs; ưu tiên CC BY nếu có) 
- Trang: 24 · Ký tự (8 trang đầu): 26535 · Đoạn ước lượng (8 trang đầu): 44 · medwidth: 0.714
- SHA-256: `b6498d38bde76151d50fa9e93441c7ca9684c7f7b941e1c633c17c51137161c0`
- Chia tập (tạm): **train**
- Tóm tắt: When a language model answers, we can usually only estimate why. We build a transformer in which every step is a Born measurement - attention $|\langle q|k\rangle|^4$ normalised over each row, a measured product in place of the feed-forward nonlinearity, and a Born readout. With its denominators held at their values for the input, each class probability is a polynomial in the word amplitudes, so its integrated-gradient evidence is computed by a finite quadrature with no quadrature error: the words' contributions sum to the class probability above its no-information share, to $10^{-11}$ or better. On e-SNLI natural language inference, with about 98k parameters outside the embedding, the model reaches $76.98 \pm 0.17$% test accuracy, level with a softmax transformer of the same size ($76.62 \pm 0.36$%). Deleting the word its evidence ranks first changes the answer in 45% of test pairs, out of the 53% any single deletion can change, against 32% for the softmax model explained the same way and 40% by its attention x gradient. Attention can look more like the words annotators highlighted, yet accounts for the answer less well: deleting the word it ranks first changes the Born Transformer's answer in 32% of pairs. The same weights compile exactly to optoelectronic optics and to qubits, and a coherent attention layer becomes one circuit equal to the model (852 CNOTs on 23 qubits). On IBM's ibm_kingston, reading only the attention overlaps by Hadamard tests, the device gave the model's answers on two short test pairs and kept or changed them under deletion as the model does; the evidence itself did not yet survive the device, and we work out the shots and calibration that measuring it on hardware would need.

### doc02 — PolicyIK: High-Precision Inverse Kinematics for Robot Arms with Reinforcement Learning
- File: `data/raw/doc02_arxiv_2611.05372.pdf`
- arXiv: https://arxiv.org/abs/2611.05372
- Tác giả: Yuhan Liu, Xinqi Liu, Zixuan Dong, Keith W. Ross, Shenji Wan
- Công bố: 2026-11-03
- License: arXiv perpetual (mặc định — xác nhận trên trang abs; ưu tiên CC BY nếu có) 
- Trang: 29 · Ký tự (8 trang đầu): 30704 · Đoạn ước lượng (8 trang đầu): 58 · medwidth: 0.647
- SHA-256: `3606c4fc9f9a972d29484992650f79e53ec4d02221451cc6f779baed3ae74626`
- Chia tập (tạm): **train**
- Tóm tắt: Inverse kinematics (IK) converts end-effector pose commands into joint motion, and many vision-language-action (VLA) policies rely on it to act on a given arm and to transfer across embodiments. Precise IK remains laborious: redundancy and singularities complicate the inverse mapping, execution depends on hand-tuned controllers, and training data on physical robots are costly to collect. We present PolicyIK, a goal-conditioned reinforcement learning policy for high-precision IK. It updates joint-position references from pose feedback and observes its accumulated reference relative to the measured joints, so it can retain the offset that the position controller needs at rest. Two-scale pose errors with an error-dependent action gain resolve millimeter residuals while preserving large motions. Progress and dwell rewards teach it to both reach the tolerance and stay within it. In simulation, a single attempt by the trained PPO policy keeps the mean errors over the final second within 1 mm and 0.2° on 93.5% of held-out tasks, and a deployment protocol raises success to 98.9%. When trained directly on a physical arm with an off-policy RL learner, PolicyIK achieves higher reaching and holding success than all four classical IK controllers under the same time budgets. In simulated pick-and-place, PolicyIK executes the end-effector commands of the $π_{0.5}$ VLA policy with 95.7% success. These results show that reinforcement learning can provide high-precision inverse kinematics for robot arms. Code is available at https://github.com/Tinaliu0123/PolicyIK.

### doc03 — A Bayesian Optimized Biquad Filter-Burg Model for Real-Time EEG Phase Estimation
- File: `data/raw/doc03_arxiv_2611.05374.pdf`
- arXiv: https://arxiv.org/abs/2611.05374
- Tác giả: Ivan Martinez-Kay, Tatiana Kardashina, ShiNung Ching, Eric C. Leuthardt, Benjamin T. Acland
- Công bố: 2026-11-03
- License: arXiv perpetual (mặc định — xác nhận trên trang abs; ưu tiên CC BY nếu có) 
- Trang: 24 · Ký tự (8 trang đầu): 27284 · Đoạn ước lượng (8 trang đầu): 49 · medwidth: 0.768
- SHA-256: `d63678d11a8f66f8a72d5935e20392d7a3fd5fb2b1c738ba6710dbdca312e2b9`
- Chia tập (tạm): **train**
- Tóm tắt: Real-time phase estimation on stimulus-aligned transient EEG is critical for closed-loop neuromodulation systems targeting the theta-band, yet most real-time phase estimation methods have been developed and validated on resting-state, high-fidelity signals in the alpha band. Recent work has pursued deep learning architectures, while individualized classical bandpass filter tuning remains underexplored. This study characterizes the spectral and temporal properties of non-anticipative bandpass filtering and demonstrates the performance gains achieved through individualized tuning. We present a Bayesian-Optimized Biquad Filter-Burg (BOB) model evaluated on EEG recorded during peripheral vibrotactile stimulation of the left median nerve (theta, N=20 healthy subjects) and on resting-state recordings from the Max Planck Institute's LEMON dataset (alpha, N=20 healthy subjects). BOB was benchmarked against the Deep Dual-Branch Complex Neural Network (DBCNN), EEG Phase Prediction Network (EPN), Phastimate, and Phase Estimation with Autoregressive Padding (PEAP) under matched testing conditions: channel selection, individualized optimization, evaluation time points, and an offline reference phase obtained through zero-phase filtering and the Hilbert transform. Under these testing conditions, BOB achieved matched or better performance than these models at a fraction of the calibration time.

### doc04 — Do Ray-Traced Cities Make a Better Channel Prior for an Unseen Site? A Pre-Registered Study in Simulation, and a Test on Measured Channels that Reverses It
- File: `data/raw/doc04_arxiv_2611.05128.pdf`
- arXiv: https://arxiv.org/abs/2611.05128
- Tác giả: Krish Patel
- Công bố: 2026-11-03
- License: arXiv perpetual (mặc định — xác nhận trên trang abs; ưu tiên CC BY nếu có) 
- Trang: 11 · Ký tự (8 trang đầu): 24314 · Đoạn ước lượng (8 trang đầu): 38 · medwidth: 0.765
- SHA-256: `7ca97f2293557d500800151fa5b49060afcbd183477f3fa33d344672792ee150`
- Chia tập (tạm): **test**
- Tóm tắt: Channel estimators at a newly deployed base station usually start from 3GPP stochastic channel models, which describe no particular street. We ask whether a channel prior pooled from many ray-traced cities serves an unseen site better than the 3GPP CDL models, and whether learned estimators make the difference. With Sionna RT on 14 city scenes, LMMSE estimation from covariance priors, leave-one-city-out evaluation, and pass/fail bars written down before each main experiment, we find in simulation that the pooled prior sits about 0.6 dB from a site-trained estimator with no site measurements, about what CDL reaches after 50 measurements. Learned models added little: at most 0.65 dB in estimation, and in channel prediction a simple classical method beat CNN predictors by 1.8-12 dB from 2 ms ahead. On measured channels from the DICHASUS outdoor dataset (1.272 GHz, three 2x8 arrays on one building) the result reversed: the pooled ray-traced prior was 3.2-4.1 dB worse than CDL. The simulated channels were too clean; with users at the real distances, even a scattering level tuned from 50 site measurements left the prior about 2 dB behind CDL. A pre-registered follow-on on two more measured environments found the generic CDL prior 2.1-4.7 dB from a site-trained one: no further in a factory hall than on the street, furthest in a small lab room. Finally, a hallway model calibrated to measurements by differentiable ray tracing reproduced delay spread, but as a prior in an unmeasured part of the hallway it was 4.5 dB worse than CDL on the full array. All measured results come from one sounder.

### doc05 — Remap for ALE Hydrodynamics via Direct Interpolation and Constraint Optimization
- File: `data/raw/doc05_arxiv_2611.05327.pdf`
- arXiv: https://arxiv.org/abs/2611.05327
- Tác giả: Brendan Keith, Dohyun Kim, Boyan Lazarov, Ketan Mittal, Cosmin G. Petra, Mathias R. Schmidt, Vladimir Z. Tomov
- Công bố: 2026-11-03
- License: arXiv perpetual (mặc định — xác nhận trên trang abs; ưu tiên CC BY nếu có) 
- Trang: 13 · Ký tự (8 trang đầu): 29961 · Đoạn ước lượng (8 trang đầu): 63 · medwidth: 0.857
- SHA-256: `fb63347e328e724b9835e0a8a490bb72ae4c58a78a7130a78a465fa89153d638`
- Chia tập (tạm): **test**
- Tóm tắt: This work presents an optimization-based remap approach for arbitrary Lagrangian-Eulerian (ALE) hydrodynamics that preserves sharp features and physical bounds while conserving global quantities such as volume, mass, momentum, and total energy. Achieving these properties is the main challenge in remap methods. The presented approach is well-suited for high-order finite element (FE) discretizations and ALE methods that allow for large, purely Lagrangian displacements between successive remeshing and remapping steps. Recent advances in parallel, GPU-capable interpolation routines enable the initial transfer of all fields via direct physical-space interpolation, avoiding computationally costly and diffusive pseudo-transient PDE-based advection. The interpolation produces bounded fields with minimal numerical diffusion. However, it may violate the desired conservation of global properties. Thus, a subsequent optimization step restores conservation while preserving physical bounds. The presented method provides minimally diffusive remapping of finite element fields of arbitrary order. Moreover, it directly remaps quantities defined at integration points, eliminating the need for projection onto finite element spaces. The approach also mitigates typical challenges associated with synchronizing primal variables and conserved quantities in advection-based remap methods. The proposed optimization-based remap method is evaluated using standard two- and three-dimensional remap benchmarks and full ALE hydrodynamics simulations.

### doc06 — ConvexAD: differentiable phase retrieval with geometric regularization for high-strain, low-signal Bragg coherent diffraction imaging
- File: `data/raw/doc06_arxiv_2611.05020.pdf`
- arXiv: https://arxiv.org/abs/2611.05020
- Tác giả: Matteo Masto, Ewen Bellec, Etienne Polack, Jiangtao Zhao, Vincent Favre-Nicolin, Steven J. Leake, Tobias Schülli, Marie-Ingrid Richard
- Công bố: 2026-11-03
- License: arXiv perpetual (mặc định — xác nhận trên trang abs; ưu tiên CC BY nếu có) 
- Trang: 21 · Ký tự (8 trang đầu): 21873 · Đoạn ước lượng (8 trang đầu): 28 · medwidth: 0.623
- SHA-256: `69d7828e1cfddb442289e5f53d99acc7e220789fe1ffc1a23972b634d5a9b49e`
- Chia tập (tạm): **train**
- Tóm tắt: Bragg Coherent Diffraction Imaging (BCDI) relies on phase retrieval (PR), a non-convex, ill-posed inverse problem whose conditioning is degraded by factors like noise, partial coherence, and strain or crystallographic defects in the imaged nanocrystal. Conventional approaches, including alternating projections and deep learning methods, represent the object on a dense voxel grid, which is prone to amplitude-phase mixing and becomes increasingly ill-posed under these factors, often preventing reliable three-dimensional mapping of the particle's shape and strain. Here we present ConvexAD, a gradient descent PR model that parametrizes the object shape as a convex polyhedron, built by the intersection of half-spaces and enforces flat amplitude within it by construction. This geometric regularization eliminates amplitude-phase mixing and reduces the number of trainable parameters, hence facilitating the convergence of the PR. Implemented in JAX for native GPU acceleration and forward-model flexibility, ConvexAD is validated on simulated and experimental BCDI data, where it outperforms conventional and deep learning assisted PR at high strain, low signal, and reduced coherence, extending the conditions under which quantitative BCDI reconstruction is achievable.

### doc07 — Suppressing Misaligned Behaviors in Language Models, Durably
- File: `data/raw/doc07_arxiv_2611.05358.pdf`
- arXiv: https://arxiv.org/abs/2611.05358
- Tác giả: Luxi He, Pengcheng Jiang, Jifan Zhang, Jiawei Han, Danqi Chen
- Công bố: 2026-11-03
- License: arXiv perpetual (mặc định — xác nhận trên trang abs; ưu tiên CC BY nếu có) 
- Trang: 31 · Ký tự (8 trang đầu): 30969 · Đoạn ước lượng (8 trang đầu): 61 · medwidth: 0.648
- SHA-256: `b68435c1e4dda34113c724d39a577865a8f1522167ec43e2906fcce774dcaed3`
- Chia tập (tạm): **train**
- Tóm tắt: Undesired model behaviors can emerge or re-emerge at any stage of training. Once observed, how effectively can we suppress them? To study this question, we first construct two model organisms--language models deliberately trained to exhibit a specific misalignment--that differ in what triggers the behavior. The narrow-trigger organism misbehaves only when the prompt contains a specific cue: it cheats on multiple-choice questions by following a planted hint that points to a wrong answer, and behaves normally otherwise. The broad-trigger organism has no such cue: after fine-tuning on insecure code, it gives harmful responses across a wide range of open-ended prompts. We then formalize post-hoc behavioral suppression and evaluate methods along three criteria: immediate suppression of the target behavior, durability under further training, and preservation of general capability. We compare standard methods--SFT, GRPO, and gradient-ascent unlearning--along these dimensions. Building on prior work on alignment shallowness, we hypothesize that more durable suppression requires the ability to recover from a wider range of misalignment states. We introduce Prefix-Expanded Adversarial Reinforcement Learning (PEARL), a GRPO variant that augments rollouts with continuations from intermediate states sampled along cached organism trajectories. Across both organism settings and two model families (Qwen3-4B, GPT-OSS-20B), PEARL achieves strong immediate suppression while preserving task accuracy, and remains durable under further fine-tuning on either the organism's data or unrelated data. It obtains the greatest benefit when the undesirable behavior is broad and cannot be addressed through targeted SFT. Together, our framework and method offer a step toward more durable post-hoc removal of undesired behaviors.

### doc08 — GUILD: Guided Iterative Data Collection for Imitation Learning
- File: `data/raw/doc08_arxiv_2611.05368.pdf`
- arXiv: https://arxiv.org/abs/2611.05368
- Tác giả: Shivin Dass, Kevin Nguyen, Rohan Yelandur, Junhong Xu, Roberto Martín-Martín
- Công bố: 2026-11-03
- License: arXiv perpetual (mặc định — xác nhận trên trang abs; ưu tiên CC BY nếu có) 
- Trang: 31 · Ký tự (8 trang đầu): 31076 · Đoạn ước lượng (8 trang đầu): 43 · medwidth: 0.647
- SHA-256: `b362785a413a292fac29772dd28c9a81328e4e1459b73849c9f71aeb9a49ad41`
- Chia tập (tạm): **train**
- Tóm tắt: Imitation learning policies in robotics are trained on datasets collected through costly real-world teleoperation. Often, the data-collection process is unguided, relying on the teleoperator's intuition, resulting in data that contributes little to overall policy performance. Recent work has shown that curating such unguided datasets can substantially improve policy performance, but these approaches operate by filtering existing datasets after collection and therefore do not prevent the acquisition of uninformative data. In this work, we propose GUILD, a novel Guided Data Collection (GDC) method that actively reasons about which data should be collected to maximize downstream policy performance. We introduce an iterative framework that alternates between 1) task proposal and data collection and 2) data evaluation to close the loop. For task proposal, we leverage semantic priors from vision-language models to identify relevant environments, object configurations, and goals for data collection. However, since semantic relevance does not imply policy improvement, we perform data evaluation. By leveraging predictive data attribution we approximate how the collected trajectories influence policy performance on a target deployment setting. This signal is then used as feedback to guide subsequent data collection, closing the data collection loop. We evaluate our approach in simulation and real robot settings, demonstrating that guided data collection substantially improves sample efficiency and deployment performance compared to passive data collection strategies, multiple baselines and experienced roboticists. More information at https://robin-lab.cs.utexas.edu/guild2026/
