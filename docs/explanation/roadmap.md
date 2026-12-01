# Roadmap

## Goal

The goal is rebuildable source code for Screamer.  The first target is the
original DOS platform.  Later targets are modern platforms, starting with the
current host.

## Constraints

- The original build uses Watcom C/C++ 32-bit with the DOS/4GW extender.
- The project can rebuild the program with OpenWatcom V2.  OpenWatcom V2
  builds on macOS and targets 32-bit DOS.
- The project can run and test the original and the rebuild in DOSBox.
- The shipped artifacts are the reference.  Every format claim needs evidence
  from those artifacts.

## Milestones

### M0: Reconnaissance (done)

- Inventory the distribution and the installed game.
- Parse the LE headers and the object tables.
- Confirm the toolchain, the runtime, and the extender.
- Record the open questions.

### M1: Program map

- Resolve the entry alignment with a DOSBox debugger session (done).
- Find `main` and the subsystem entry points (done: `main` is at object
  offset `0x10020`).
- Map the code object into functions with names and roles (in progress:
  `main` and its 13 callees carry names, the 32 `unknown` records reachable
  from the ten verified and rebuilt roots carry names, and the new
  candidates await mapping).
- Map the data references: video, sound, input, file I/O, network.
- Record the call graph for the main loop and the menu system.

### M2: Format decoders

- Decode the graphics format (`GFX/GRAF.DAT`, `GFX/MENU.DAT`, `GFX/GAME.DAT`)
  (done: the container, the LZW members, the sprites, the fonts, and the PCX
  images have decoders, and the review confirms the exported assets).
- Decode the map and index formats (`DATA/MAP*`, `DATA/GEN.DAT`,
  `DATA/LOCAL.DAT`, `TABS/*`) (in progress: the `DATA` files are LZW text with
  the track and the car lists, and the loaders are known).
- Decode the HMI `ADLIB-` music bank (done: the bank decoder reports the
  header, the instrument table, and the instrument data).
- Decode the sample bank (`DATA/SOUND.DAT`) (done: the sample decoder joins
  the `SOUND_FX` records and exports WAV files).
- Verify each decoder against the original data (done: the pipeline check holds
  the bank header, the sample flags, and the song header).

### M3: Rebuild

- Rebuild the program in C or C++ for 32-bit DOS with OpenWatcom V2 (in
  progress: four hundred and ninety-one named modules are rebuilt with the harness and the
  store in `tools/rebuild`: the eleven modules of the earlier batches, the
  twelve Phase A modules, the twenty-four Phase B modules from
  `music_bank_reset` at `0x2f9b0` through `main invoker` at `0xd4324`,
  including `sound_update` at `0x81a70`, and the
  first thirty-two Phase C modules `graphics_load` at `0x10ba4`, `stream_close` at
  `0x4c38d`, `memory_free` at `0x2f205`, `panel_draw_centered` at `0x2e7cc`, the
  run-time `free` at `0xd2008`, `race_cleanup` at `0x2a1b0`, `vis_tab_load` at
  `0x4d030`, `object_state_save` at `0x1ccd8`, `input_poll` at `0x26448`,
  `race_loop` at `0x27700`, `setup_load` at `0x1bb58`, `music_play` at
  `0x2ff14`, `race_state_begin` at `0x294c8`, `net_race_screen` at `0x28ba4`,
  `dos_memory_alloc` at `0x2f0fc`, `video_present` at `0x27ec8`,
  `resource_free` at `0x2f470`, `list_create` at `0x2ecf8`, `pool_init` at
  `0x2f904`, `__fprtf` at `0xd429f`, `race_session_start` at `0x128e0`,
  `music_start` at `0x2ffc4`, `race_end` at `0x279a4`, `controls_load` at
  `0x1b304`, `memory_alloc` at `0x2f172`, `overlay_dispatch` at
  `0x28160`, `palette_build` at `0x15720`, `fade_update` at `0x29818`,
  `persptab_load` at `0x4cf94`, `config_load` at `0x1bf38`, `fopen` at
  `0x4c08d`, `resource_read` at `0x2efc2`, and the first twenty-six Phase D
  modules `race_panel_4` at `0x2e724`, `engine_interface_init` at `0x10810`,
  `race_frame` at `0x2807c`, `replay_read` at `0x22e94`, `main` at
  `0x10020`, `resource_find` at `0x2f25f`, `motion_update` at `0x21e6c`,
  `frame_update` at `0x27f94`, `object_slide_step` at `0x1df34`,
  `music_bank_load` at `0x2f9e0`, `camera_update` at `0x8ac78`,
  `stream_read` at `0x4c4e5`, `malloc` at `0xd1f25`, `replay_write` at
  `0x22f54`, `object_load` at `0x10bfc`, `mouse_init` at `0x1f1a0`,
  `sound_effects_update` at `0x81ab0`, `input_map` at `0x211e0`,
  `object_proximity_check` at `0x1e30c`, `resource_get` at `0x2eed0`,
  `object_transform` at `0x1cd44`, `race_start` at `0x27770`,
  `engine_init` at `0x127a0`, `memory_error_report` at `0x2edad`,
  `object_drive_step` at `0x1cee0`, `frame_timer` at `0x1fc38`, the first
  twenty-four Phase E modules `object_update_all` at `0x2786c`, `keyboard_hook` at
  `0x14e20`, `object_integrate` at `0x1d6bc`, `race_panel_0` at `0x2e0b4`,
  `net_player_add` at `0x2dddc`, `object_init_from_file` at `0x4cc10`,
  `pcx_load` at `0x1b5a4`, `race_panel_3` at `0x2e58c`,
  `overlay_queue_update` at `0x289bc`, `opponent_update` at `0x20954`,
  `loading_screen` at `0x2a364`, `race_heading_update` at `0x29610`,
  `menu_frame` at `0x29f80`, `list_file_load` at `0x15460`,
  `object_revolution_step` at `0x1d30c`, `startup` at `0x30170`,
  `joystick_update` at `0x24da0`, `menu_space_init` at `0x29d08`,
  `object_gear_step` at `0x1d834`, `object_collision` at `0x1e00c`,
  `object_car_link` at `0x1c84c`, `race_panel_2` at `0x2e21c`, `ai_update`
  at `0x205c4`, `sound_bank_load` at `0x1f2e0`, and the first twelve Phase F modules
  `car_setup` at `0x142ec`, `file_error_report` at `0x4bf88`, `player_car_init`
  at `0x136cc`, `net_race_lobby` at `0x2d7c4`, `player_view_setup` at
  `0x19ae8`, `race_data_load` at `0x131a8`, `track_progress_update` at
  `0x1db94`, `player_steering_update` at `0x1629c`, `race_record_save` at
  `0x2e82c`, `player_car_view_update` at `0x16f34`, `race_results_screen`
  at `0x2a558`, and `championship_screen` at `0x2cf68`, the Phase G module
  `engine_rpm_update` at `0x18db0`, and the Phase H modules `options_screen`
  at `0x21338`, `car_camera` at `0x1a930`, `menu_objects_init` at
  `0x2aab8`, `player_car_link` at `0x15c1c`, `map_object_update` at
  `0x2b9cc`, `spline_interpolate` at `0x22744`,
  `player_car_skid_update` at `0x17d14`, `name_entry_screen` at `0x2c430`,
  `race_radar` at `0x23a94`, `car_sound_update` at `0x242bc`,
  `name_entry_letter_update` at `0x2b660`, `race_records_screen` at
  `0x2d4b8`, the Phase I module `player_car_reset_update` at `0x18528`, and
  the Phase J modules `player_route_camera` at `0x1a630`,
  `player_track_node_update` at `0x1821c`,
  `player_car_suspension_update` at `0x168b4`,
  `map_object_place` at `0x2b044`, and `car_collision_response` at `0x17828`,
  and `track_nearest_node` at `0x120c0`, and `car_select_screen` at
  `0x2bedc`, and `track_select_screen` at `0x2c188`, and `choice_load` at
  `0x1bbc8`, and `menu_text_update` at `0x29918`, and
  `player_car_cornering_update` at `0x16ca0`, and `race_hud_draw` at
  `0x23420`, and the Phase K modules `player_view_orbit` at `0x1a3b8`,
  `opponent_avoid_player` at `0x1e414`, `traffic_collision_pass` at
  `0x175dc`, and `view_transition_update` at `0x19f00`, and `opponent_start` at
  `0x124c0`, and `spline_load` at `0x1af70`, and `sound_emitter_update` at
  `0x21b9c`, and `dos_datetime_set` at `0x1fa2c`, and
  `player_car_contact_update` at `0x166a8`, and `opponent_path_update` at
  `0x20b1c`, and `member_list_load` at `0x1b394`, and `opponent_route_setup` at
  `0x1517c`, and the Phase L modules `car_collision_pass` at `0x1d00c`,
  `track_select_update` at `0x2cc98`, `palette_shade_build` at `0x258d0`,
  `hud_panel_show` at `0x27a5c`, `credits_scroll` at `0x27c34`,
  `car_proximity_pass` at `0x17408`, `player_state_snapshot` at `0x1ed04`,
  `wheel_contact_update` at `0x11a30`, and `map_object_finish` at `0x2b494`,
  and `func_1e914` at `0x1e914`, and `path_playback_update` at `0x23038`, and
  `quit_confirm_screen` at `0x219ec`, and `race_lap_complete` at `0x19678`, and
  `championship_screen_init` at `0x2c7a8`, and `race_intro_update` at `0x20d20`,
  and `race_session_run` at `0x1fd70`, and `traffic_object_link` at `0x1ef68`,
  and `collision_cell_test` at `0x11ccc`, and `race_simulation_update` at
  `0x2003c`, and `race_finish_update` at `0x21058`, and `music_load` at
  `0x2fcec`, and `lzw_bit_read` at `0x4d844`, and `car_select_update` at
  `0x2cb20`, and `matrix_compose` at `0x82258`, and `sound_range_update` at
  `0x830c8`, and `sound_mix_prepare` at `0x8aa60`, and `radar_world_draw` at
  `0x1057c`, and `video_copy` at `0x8beb8`, and `player_lap_progress_update`
  at `0x194a0`, and `text_measure` at `0x254a8`, and `traffic_step` at
  `0x1eae0`, and `opponent_curve_eval` at `0x22378`, and `sound_event_render`
  at `0x836ac`, and `func_1e7b4` at `0x1e7b4`, and
  `object_revolution_matrix` at `0x1d55c`, and
  `championship_result_apply` at `0x29bac`, and
  `quad_point_test` at `0x1c13c`, and
  `player_car_spin_update` at `0x188b8`, and
  `unr_file_load` at `0x4c98c`, and
  `gauge_marker_draw` at `0x2392c`, and
  `player_car_wheel_effect_start` at `0x19828`, and
  `game_mode_100_start` at `0x12f50`, and
  `player_brake_update` at `0x16150`, and
  `stream_read_text` at `0x4c695`, and
  `race_view_reset` at `0x13580`, and
  `race_clock_update` at `0x18a14`, and
  `font_load` at `0x25658`, and
  `background_scale` at `0x83ca8`, and
  `text_draw` at `0x25020`, and
  `sound_range_reset` at `0x82e0c`, and
  `spline_table_load` at `0x14fb8`, and
  `path_keyframe_append` at `0x231f0`, and
  `race_position_update` at `0x20428`, and
  `replay_load` at `0x1b840`, and
  `material_load` at `0x4cd9c`, and
  `terrain_contact_update` at `0x1cbac`, and
  `player_car_wheel_effect_update` at `0x19980`, and
  `player_segment_update` at `0x11f98`, and
  `sound_source_frame_select` at `0x8b1d4`, and
  `body_point_collision_detect` at `0x11e74`, and
  `championship_record_select` at `0x293a8`, and
  `sla_marker_check` at `0x18ba8`, and
  `lzw_block` at `0x4d4c4`, and
  `sound_voice_setup` at `0x8adac`, and
  `traffic_push_response` at `0x17b54`, and
  `camera_project` at `0x82c14`, and
  `cd_check_screen` at `0x15874`, and
  `car_collision_push` at `0x1d200`, and
  `replay_load_atk` at `0x1ba4c`, and
  `replay_save` at `0x1b738`, and
  `player_segment_apply` at `0x16b98`, and
  `sprite_load` at `0x257b0`, and
  `angle_approach` at `0x22018`, and
  `player_cockpit_camera` at `0x1a2bc`, and
  `game_mode_10_start` at `0x12d0c`, and
  `path_playback_apply` at `0x23328`, and
  `tri_point_test` at `0x1c38a`, and
  `sound_source_collect` at `0x833a4`, and
  `scene_setup` at `0x15984`, and
  `traffic_simulation_update` at `0x201d0`, and
  `race_records_screen_init` at `0x2c954`, and
  `sound_source_frame_prepare` at `0x8affc`, and
  `opponent_records_init` at `0x15378`, and
  `player_screen_offset` at `0x18ccc`, and
  `member_open` at `0x4c128`, and
  `sound_event_transform` at `0x835c0`, and
  `name_entry_update` at `0x2ce84`, and
  `net_race_lobby_init` at `0x2ca40`, and
  `basis_transform_build` at `0x8b610`, and
  `camera_pose_build` at `0x1a144`, and
  `map_object_line_select` at `0x2b308`, and
  `angle_step` at `0x21f40`, and
  `replay_save_atk` at `0x1b974`, and
  `race_finish_laps_update` at `0x20ec8`, and
  `player_car_surface_effect_update` at `0x1814c`, and
  `stream_seek` at `0x4c5c7`, and
  the Phase T module `race_frame_update` at `0x1ff70`, and the Phase T module
  `choice_save` at `0x1be6c`, and the Phase T module `func_11230` at `0x11230`,
  and the Phase T module `cockpit_load` at `0x1b23c`, and the Phase T module
  `lzw_expand` at `0x4d3fc`, and the Phase T module `volume_bar_draw` at
  `0x23dfc`, and the Phase T module `object_unload` at `0x11304`, and the Phase T
  module `view_fade_out` at `0x21da8`, and the Phase T module
  `spatial_grid_relocate` at `0x4cb4c`, and the Phase T module
  `sound_variant_select` at `0x24a84`, and the Phase T module
  `map_collision_check` at `0x11c00`, and the Phase T module
  `screen_object_lists_init` at `0x2dff4`, and the Phase T module
  `credits_fade_out` at `0x27e08`, and the Phase T module
  `race_finish_time_update` at `0x20f98`, and the Phase T module
  `replay_buffer_init` at `0x22c88`, and the Phase T module `cd_check` at
  `0x157b8`, and the Phase T module `replay_playback_start` at `0x14d2c`, and
  the Phase T module `object_duplicate` at `0x10ed4`, and the Phase T module
  `func_1e700` at `0x1e700`, and the Phase T module `car_nearby_mark` at
  `0x126e4`, and the Phase T module `object_request` at `0x114b4`, and the
  Phase T module `point_height_probe` at `0x1bfd4`, and the Phase T module
  `sound_queue_promote` at `0x2497c`, and the Phase T module
  `player_nearby_mark` at `0x12378`, and the Phase U module
  `game_mode_4_start` at `0x12e18`, and the Phase U module
  `body_point_place` at `0x1ce38`, and the Phase U module
  `player_body_point_place` at `0x17c6c`, and the Phase U module
  `track_marker_load` at `0x1b198`, and the Phase U module
  `basis_rotation_mirror` at `0x82074`, and the Phase U module
  `object_chunk_find` at `0x11410`, and the Phase U module
  `basis_rotation_build` at `0x81fd0`, and the Phase U module
  `replay_view_update` at `0x202c0`, and the Phase U module
  `screen_mode_set` at `0x4c850`, and the Phase U module
  `alfile_load` at `0x4c3e6`, and the Phase U module
  `car_camera_select` at `0x1aec4`, and the Phase U module
  `traffic_nearby_mark` at `0x12424`, and the Phase U module
  `cache_resource` at `0x2f062`, and the Phase U module
  `lzw_init` at `0x4d360`, and the Phase U module
  `sound_variant_next` at `0x24b48`, and the Phase U module
  `sound_queue_update` at `0x24880`, and the Phase U module
  `curve_speed` at `0x222e0`, and the Phase U module
  `traffic_body_point_place` at `0x1f108`, and the Phase U module
  `game_mode_1_start` at `0x12c0c`, and the Phase U module
  `sound_source_update` at `0x8a958`, and the Phase U module
  `object_list_link` at `0x11568`, and the Phase U module
  `traffic_event_read` at `0x1eed8`, and the Phase U module
  `func_1e670` at `0x1e670`, and the Phase U module
  `pcx_decode` at `0x4d098`, and the Phase V module
  `func_118e8` at `0x118e8`, and the Phase V module
  `func_11714` at `0x11714`, and the Phase V module
  `player_throttle_update` at `0x160a4`, and the Phase V module
  `race_finish_overlay_2` at `0x2414c`, and the Phase V module
  `race_finish_overlay_1` at `0x240c4`, and the Phase V module
  `traffic_reset` at `0x1ec7c`, and the Phase V module
  `view_mode_dispatch` at `0x19e78`, and the Phase V module
  `direction_angle` at `0x226bc`, and the Phase V module
  `game_mode_20_start` at `0x13120`, and the Phase V module
  `cd_audio_volume_set` at `0x265b4`, and the Phase V module
  `sound_enqueue` at `0x247fc`, and the Phase V module
  `sound_reset` at `0x2471c`, and the Phase V module
  `game_mode_40_start` at `0x130a0`, and the Phase V module
  `shade_rect` at `0x25d28`, and the Phase V module
  `point_rotate_x` at `0x221fc`, and the Phase V module
  `sound_effect_delay` at `0x24c4c`, and the Phase V module
  `acos_table_build` at `0x4d260`, and the Phase V module
  `point_hit_probe` at `0x1c0ac`, and the Phase V module
  `race_finish_ghost_update` at `0x23f50`, and the Phase V module
  `race_data_release` at `0x156a8`, and the Phase V module
  `video_selector_setup` at `0x8bc7c`, and the Phase V module
  `bios_tick_reset` at `0x1f990`, and the Phase V module
  `mouse_release_wait` at `0x1f8dc`, and the Phase V module
  `point_rotate_y` at `0x2218c`, and the Phase W module
  `cd_audio_table_build` at `0x262fc`, and the Phase W module
  `point_rotation_flags` at `0x224dc`, and the Phase W module
  `angle_filter` at `0x2211c`, and the Phase W module
  `object_lookup` at `0x110d0`, and the Phase W module
  `map_object_progress_sum` at `0x2b3e4`, and the Phase W module
  `track_timer_update` at `0x1960c`, and the Phase W module
  `sound_effect_repeat` at `0x24cc8`, and the Phase W module
  `race_menu_handler` at `0x2a214`, and the Phase W module
  `camera_basis_patch` at `0x8a9e8`, and the Phase W module
  `mmp_file_load` at `0x4cae4`, and the Phase W module
  `func_2f4ee` at `0x2f4ee`, and the Phase W module
  `sound_effect_list_init` at `0x24600`, and the Phase W module
  `point_rotate_y_float` at `0x22278`, and the Phase W module
  `object_list_release_all` at `0x115f8`, and the Phase W module
  `menu_line_value_next` at `0x298b4`, and the Phase W module
  `sound_frame_prepare` at `0x8af08`, and the Phase W module
  `sound_queue_pop` at `0x24918`, and the Phase W module
  `sla_view_update` at `0x203c4`, and the Phase W module
  `cng_view_update` at `0x20360`, and the Phase W module
  `traffic_record_init` at `0x14970`, and the Phase W module
  `member_load` at `0x4c485`, and the Phase W module
  `race_gauges` at `0x2369c`, and the Phase W module
  `angle_in_arc` at `0x2254c`, and the Phase W module
  `array_sort` at `0x83500`, and the Phase X modules
  `track_resource_load` at `0x150f4`, `func_2f554` at `0x2f554`, and
  `race_frame_loop` at `0x1ff14`, and the Phase X module
  `sound_event_frame_select` at `0x8a848`, and the Phase X module
  `palette_file_load` at `0x4cf3c`, and the Phase X module
  `replay_frame_buffer_init` at `0x22c30`, and the Phase X module
  `race_finish_overlay_5` at `0x24264`, and the Phase X module
  `race_finish_overlay_6` at `0x2420c`, and the Phase X module
  `angle_within` at `0x22664`, and the Phase X module
  `func_11974` at `0x11974`, and the Phase X module
  `race_finish_sla_update` at `0x23fc8`, and the Phase X module
  `sound_sequence_prepare` at `0x83354`, and the Phase X module
  `memory_block_largest` at `0x2f709`, and the Phase X module
  `sound_voice_pitch_set` at `0x1f7e4`, and the Phase X module
  `basis_vector_transform` at `0x81f80`, and the Phase X module
  `bit_pattern_match` at `0x24bfc`, and the Phase X module
  `player_car_effect_update` at `0x15bac`, and the Phase X module
  `player_car_step_update` at `0x15ab8`, and the Phase X module
  `reciprocal_table_build` at `0x4d214`, and the Phase X module
  `cd_audio_q_channel_read` at `0x261e4`, and the Phase X module
  `cd_request_send` at `0x25f44`, the Phase X module
  `race_finish_cng_update` at `0x2401c`, and the Phase X module
  `sound_variant_lookup` at `0x247ac`, and the Phase X module
  `sound_voice_sample_set` at `0x1f764`, and the Phase Y module
  `func_113c8` at `0x113c8`, and the Phase Y module
  `sprite_entry_draw` at `0x25b10`, and the Phase Y module
  `opponent_score_update` at `0x18b60`, and the Phase Y module
  `exit_with_message` at `0x30389`, and the Phase Y module
  `cd_audio_track_info_request` at `0x26120`, and the Phase Y module
  `camera_relative_angles` at `0x4bee0`, the Phase Y module
  `sound_effect_trigger` at `0x24d30`, and the Phase Y module
  `sound_queue_start` at `0x24a28`, and the Phase Y module
  `net_menu_enter` at `0x2df68`, and the Phase Y module
  `map_object_record_init` at `0x2b450`, and the Phase Y module
  `track_stream_open` at `0x25aac`, and the Phase Y module
  `state_cells_set` at `0x8bd54`, and the Phase Y module
  `cd_audio_status_request` at `0x260e0`, and the Phase Y module
  `replay_playback_begin` at `0x22db8`, and the Phase Y module
  `camera_reference_update` at `0x212d0`, and the Phase Y module
  `cd_audio_disc_info_request` at `0x260a0`, and the Phase Y module
  `row_offset_table_build` at `0x4d2dc`, and the Phase Y module
  `map_file_load` at `0x4c94c`, and the Phase Y module
  `car_collision_step` at `0x1c7d0`, and the Phase Y module
  `cd_audio_tick` at `0x25f90`, and the Phase Y module
   `race_finish_mode_2_update` at `0x23f14`, and the Phase Y module
   `race_finish_mode_1_update` at `0x23ed8`, and the Phase Y module
   `object_block_tag` at `0x118a4`, and the Phase Y module
   `object_slot_acquire` at `0x11660`, and the Phase Z module
   `sound_voice_finished` at `0x1f834`, and the Phase Z module
   `object_load_by_name` at `0x11060`, and the Phase Z module
   `object_handle_table_load` at `0x119cc`, and the Phase Z module
   `stricmp` at `0x4d9ba`, and the Phase Z module
   `cd_audio_track_query` at `0x261a8`, and the Phase Z module
   `traffic_effect_update` at `0x15b44`, and the Phase Z module
   `player_effect_update` at `0x15b08`, and the Phase Z module
   `sound_source_pose_copy` at `0x8afc4`, and the Phase Z module
   `sqrt` at `0x22bec`, and the Phase Z module
   `race_finish_overlay_3` at `0x241d4`, and the Phase Z module
   `music_select` at `0x2febc`, and the Phase Z module
   `filter_update_int` at `0x22bb4`, and the Phase Z module
   `map_data_release` at `0x4cef4`, and the Phase Z module
   `player_physics_update` at `0x15a80`, and the Phase Z module
   `data_blit` at `0x102b0`, and the Phase Z module
   `cd_audio_stop` at `0x264b8`, and the Phase Z module
   `object_list_bind` at `0x11850`, and the Phase Z module
   `object_list_refresh` at `0x117fc`, and the Phase Z module
   `object_list_tag_toggle` at `0x117a0`, and the Phase Z module
   `traffic_event_flush` at `0x1ec48`, and the Phase Z module
   `cd_audio_play` at `0x263cc`, and the Phase Z module
   `sound_voice_acquire` at `0x1f7ac`, and the Phase Z module
   `line_clip_draw` at `0x102e4`, and the Phase Z module
   `cd_audio_resume` at `0x264f8`, and the Phase AA module
   `sound_event_next` at `0x8a8d8`, and the Phase AA module
   `replay_write_begin` at `0x22d88`, and the Phase AA module
   `trig_range_reduce` at `0x4da3a`, and the Phase AA module
   `sound_voice_stop` at `0x1f880`, and the Phase AA module
   `screen_setup_cleanup` at `0x15150`, and the Phase AA module
   `opponent_effect_update` at `0x15b80`, and the Phase AA module
   `joystick_axis_read` at `0x10263`, and the Phase AA module
   `music_volume_set` at `0x2ff84`, and the Phase AA module
   `player_effect_state_set` at `0x19478`, and the Phase AA module
   `material_data_release` at `0x4cecc`, and the Phase AA module
   `func_2f985` at `0x2f985`, and the Phase AA module
   `sound_fx_volume_set` at `0x1f8b4`, and the Phase AA module
   `attack_data_release` at `0x22d64`, and the Phase AA module
   `object_handle_table_release` at `0x11a08`, and the Phase AA module
   `gameport_pulse` at `0x1028c`, and the Phase AA module
   `phase_delta` at `0x1fa04`, and the Phase AA module
   `race_finish_overlay_4` at `0x240a0`, and the Phase AA module
   `race_track_load` at `0x13540`, and the Phase AA module
   `music_voice_stop` at `0x2fef4`, and the Phase AA module
   `sprite_list_flush` at `0x25af0`, and the Phase AA module
   `cd_request_submit` at `0x25f24`, and the Phase AA module
   `font_table_init` at `0x25620`, and the Phase AA module
   `sound_bank_release` at `0x1f6f8`, and the Phase AA module
   `player_previous_speed_set` at `0x15bfc`, and the Phase AB module
   `palette_set` at `0x81a05`, and the Phase AB module
   `replay_frame_buffer_release` at `0x22d44`, and the Phase AB module
   `object_handle_pair_release` at `0x111b4`, and the Phase AB module
   `object_handle_release` at `0x11148`, and the Phase AB module
   `dpmi_alloc_dos` at `0x8be93`, and the Phase AB module
   `state_init_dispatch` at `0x2be94`, and the Phase AB module
   `sound_effect_timer_clear` at `0x24d7c`, and the Phase AB module
   `video_bank_set` at `0x8c0fc`, and the Phase AB module
   `timer_set` at `0x101f6`, and the Phase AB module
   `sprite_data_release` at `0x258b8`, and the Phase AB module
   `font_data_release` at `0x25640`, and the Phase AB module
   `text_data_release` at `0x1b58c`, and the Phase AB module
   `gamespline_release` at `0x1b180`, and the Phase AB module
   `vga_dac_write` at `0x81a24`, and the Phase AB module
   `vga_retrace_wait` at `0x819f0`, and the Phase AB module
   `dpmi_free_dos` at `0x2666c`, and the Phase AB module
   `sound_render_branch_less` at `0x8afb2`, and the Phase AB module
   `sound_render_branch_greater` at `0x8afa0`, and the Phase AB module
   `func_27f80` at `0x27f80`, the Phase AB module
   `cd_volume_descriptor_read` at `0x26014`, and the Phase AB module
   `map_material_data_release` at `0x4cf2c`, and the Phase AB module
   `cd_system_shutdown` at `0x25f14`, and the Phase AB module
   `sprite_list_init` at `0x257a0`, and the Phase AB module
   `race_finish_time_ghost_update` at `0x24080`;
   one hundred and sixty-eight records are verified, one is matching, and
   four hundred and forty-three rebuilds hold the recorded difference; the `video_fill`,
  `frame_step`, `hud_update`, `music_bank_reset`, `stream_status`, and
  `engine_shutdown` modules use hand-written assembly oracles that match
  exactly).
- Keep assembly implementations to the necessary minimum.  Use C first; add
  assembly only when C cannot reproduce the original bytes, and record why.  Do
  not convert a module to assembly only to raise the verified count.
- Rebuild the data pipeline that produces the shipped data files.
- Compare the rebuild with the original: same files, same behavior (in progress:
  `tools/rebuild/diff_module.py` compares the rebuilt code with the original
  code, `run.py --strict` accepts only an exact or relocation-only function
  match, and `tools/rebuild/image_compare.py` is the whole-image gate).

### M4: Modern platform

- Port the rebuild to a modern platform.  Start with macOS on arm64.
- Replace the DOS/4GW and DOS services with host libraries.
- Replace the CD audio path with a modern audio path.

### M5: Verification

- Run differential tests between the original and the rebuild.
- Record every test with its evidence and its limits.

## Next steps

The ordered list of the remaining module functions is in `rebuild-plan.md`.
The plan follows the size order, starting with the smallest functions.

1. Follow the calls from `main` into the game subsystems (done for the first
   level: `engine_init`, `race_loop`, and `frame_update` carry names, and the
   unknown records reachable from the verified and rebuilt roots are mapped,
   and the scan now matches both prologue encodings and seeds the call targets
   of those roots; the next step maps the new candidates).
2. Decode the compression of `GAME.DAT` and `MENU.DAT` (done: the container
   and the LZW members have decoders).
3. Decode the 3D object format.  The loader is `object_load` at `0x10bfc`, and
   the chunk names are `3D_HEADER`, `3D_BLKOBJ`, `GOBJ_LIST`, and `OBJ_LIST`
   (in progress: the chunk layout is decoded).
4. Decode the graphics format (done: `GFX/MENU.DAT`, `GFX/GRAF.DAT`, and
   `GFX/GAME.DAT`).
5. Decode the map and index formats: `DATA/MAP*.DAT`, `DATA/MAP*I.DAT`,
   `DATA/GEN.DAT`, `DATA/LOCAL.DAT`, and `TABS/*.TAB` (in progress: the
   `DATA` files expand to text lists, the loaders are known, and the two `TABS`
   loaders carry a caller chain from `engine_init` with the run-time order
   `PERSPTAB` then `VIS.TAB`).
6. Decode the sound formats: `DATA/SOUND.DAT` and the HMI `ADLIB-` music bank
   (done: the bank header, the instrument table, and the instrument data carry a
   decoder and the rebuilt driver confirms the register order; the sample bank
   joins 87 members with the `SOUND_FX` lists and the loader flags, and the
   sample rate is 11025; the songs decode with the chunk table and the MIDI
   events, and the tool writes standard MIDI files; the five unlisted members
   stay unloaded).
7. Set up the OpenWatcom V2 build harness under `work/` (done: the harness is
   at `tools/rebuild`, and the first module rebuild and diff run).
8. Rebuild the next modules from the program map in size order (done: `free` at
   `0x300ec` and `exit` at `0x300be` with its helper at `0x300d6`).
9. Answer the frame question of the simple game functions (done: the original
   game files passed the Watcom stack-frame option `-of+` and the run-time files
   did not, and OpenWatcom V2 adds `mov esp,ebp` to the epilogue of a function
   that does not change ESP).
10. Rebuild `engine_shutdown` at `0x128ac` with `-of+` (done: the frame and the
    eight calls match, and the rebuild holds one extra `mov esp,ebp` restore that no
    option removes, so the module stays open as a byte-level match).
11. Rebuild the self-contained `memcpy` at `0x8c150` (done: the module matches the
    original byte for byte, the first exact match; the behavior run needs more work).
12. Rebuild the game modules in size order (in progress: the plan in
    `rebuild-plan.md` orders the remaining functions by size; the twelve Phase
    A functions, the whole twenty-four-function Phase B batch including
    `sound_update` at `0x81a70`, and the first
    thirty-two Phase C modules `graphics_load` at `0x10ba4`, `stream_close` at
    `0x4c38d`, `memory_free` at `0x2f205`, `panel_draw_centered` at `0x2e7cc`,
    the run-time `free` at `0xd2008`, `race_cleanup` at `0x2a1b0`, `vis_tab_load`
    at `0x4d030`, `object_state_save` at `0x1ccd8`, `input_poll` at `0x26448`,
    `race_loop` at `0x27700`, `setup_load` at `0x1bb58`, `music_play` at
    `0x2ff14`, `race_state_begin` at `0x294c8`, `net_race_screen` at `0x28ba4`,
    `dos_memory_alloc` at `0x2f0fc`, `video_present` at `0x27ec8`,
    `resource_free` at `0x2f470`, `list_create` at `0x2ecf8`, `pool_init` at
    `0x2f904`, `__fprtf` at `0xd429f`, `race_session_start` at `0x128e0`,
    `music_start` at `0x2ffc4`, `race_end` at `0x279a4`, `controls_load` at
    `0x1b304`, `memory_alloc` at `0x2f172`, `overlay_dispatch` at `0x28160`,
    `palette_build` at `0x15720`, `fade_update` at `0x29818`,
    `persptab_load` at `0x4cf94`, `config_load` at `0x1bf38`, `fopen` at
    `0x4c08d`, `resource_read` at `0x2efc2`, and the first twenty-six Phase D
    modules `race_panel_4` at `0x2e724`, `engine_interface_init` at `0x10810`,
    `race_frame` at `0x2807c`, `replay_read` at `0x22e94`, `main` at
    `0x10020`, `resource_find` at `0x2f25f`, `motion_update` at `0x21e6c`,
    `frame_update` at `0x27f94`, `object_slide_step` at `0x1df34`,
    `music_bank_load` at `0x2f9e0`, `camera_update` at `0x8ac78`,
    `stream_read` at `0x4c4e5`, `malloc` at `0xd1f25`, `replay_write` at
    `0x22f54`, `object_load` at `0x10bfc`, `mouse_init` at `0x1f1a0`,
    `sound_effects_update` at `0x81ab0`, `input_map` at `0x211e0`,
    `object_proximity_check` at `0x1e30c`, `resource_get` at `0x2eed0`,
    `object_transform` at `0x1cd44`, `race_start` at `0x27770`,
    `engine_init` at `0x127a0`, `memory_error_report` at `0x2edad`,
    `object_drive_step` at `0x1cee0`, `frame_timer` at `0x1fc38`, the first
    twenty-four Phase E modules `object_update_all` at `0x2786c`, `keyboard_hook` at
    `0x14e20`, `object_integrate` at `0x1d6bc`, `race_panel_0` at
    `0x2e0b4`, `net_player_add` at `0x2dddc`, `object_init_from_file` at
    `0x4cc10`, `pcx_load` at `0x1b5a4`, `race_panel_3` at `0x2e58c`,
    `overlay_queue_update` at `0x289bc`, `opponent_update` at `0x20954`,
    `loading_screen` at `0x2a364`, `race_heading_update` at `0x29610`,
    `menu_frame` at `0x29f80`, `list_file_load` at `0x15460`,
    `object_revolution_step` at `0x1d30c`, `startup` at `0x30170`,
    `joystick_update` at `0x24da0`, `menu_space_init` at `0x29d08`,
    `object_gear_step` at `0x1d834`, `object_collision` at `0x1e00c`,
    `object_car_link` at `0x1c84c`, `race_panel_2` at `0x2e21c`,
    `ai_update` at `0x205c4`, `sound_bank_load` at `0x1f2e0`, and the first
    twelve Phase F modules `car_setup` at `0x142ec`, `file_error_report` at
    `0x4bf88`, `player_car_init` at `0x136cc`, `net_race_lobby` at
    `0x2d7c4`, `player_view_setup` at `0x19ae8`, `race_data_load` at
    `0x131a8`, `track_progress_update` at `0x1db94`,
    `player_steering_update` at `0x1629c`, `race_record_save` at
    `0x2e82c`, `player_car_view_update` at `0x16f34`, `race_results_screen`
    at `0x2a558`, and `championship_screen` at `0x2cf68`, the Phase G module
    `engine_rpm_update` at `0x18db0`, and the Phase H modules `options_screen`
    at `0x21338`, `car_camera` at `0x1a930`, `menu_objects_init` at
    `0x2aab8`, `player_car_link` at `0x15c1c`, `map_object_update` at
    `0x2b9cc`, `spline_interpolate` at `0x22744`,
    `player_car_skid_update` at `0x17d14`, `name_entry_screen` at `0x2c430`,
    `race_radar` at `0x23a94`, `car_sound_update` at `0x242bc`,
    `name_entry_letter_update` at `0x2b660`, `race_records_screen` at
    `0x2d4b8`, the Phase I module `player_car_reset_update` at `0x18528`, and
    the Phase J modules `player_route_camera` at `0x1a630`,
    `player_track_node_update` at `0x1821c`,
    `player_car_suspension_update` at `0x168b4`,
    `map_object_place` at `0x2b044`, and `car_collision_response` at `0x17828`,
    and `track_nearest_node` at `0x120c0`, and `car_select_screen` at
    `0x2bedc`, and `track_select_screen` at `0x2c188`, and `choice_load` at
    `0x1bbc8`, and `menu_text_update` at `0x29918`, and
    `player_car_cornering_update` at `0x16ca0`, and `race_hud_draw` at
    `0x23420`, and the Phase K modules `player_view_orbit` at `0x1a3b8`,
    `opponent_avoid_player` at `0x1e414`, `traffic_collision_pass` at
    `0x175dc`, and `view_transition_update` at `0x19f00`, and
    `opponent_start` at `0x124c0`, and `spline_load` at `0x1af70`, and
    `sound_emitter_update` at `0x21b9c`, and `dos_datetime_set` at `0x1fa2c`,
    and `player_car_contact_update` at `0x166a8`, and `opponent_path_update` at
    `0x20b1c`
    and `member_list_load` at `0x1b394`, and `opponent_route_setup` at `0x1517c`,
    and the Phase L modules `car_collision_pass` at `0x1d00c`,
    `track_select_update` at `0x2cc98`, `palette_shade_build` at `0x258d0`,
    `hud_panel_show` at `0x27a5c`, `credits_scroll` at `0x27c34`,
    `car_proximity_pass` at `0x17408`, `player_state_snapshot` at `0x1ed04`,
    `wheel_contact_update` at `0x11a30`, and `map_object_finish` at `0x2b494`,
    and `func_1e914` at `0x1e914`, and `path_playback_update` at `0x23038`,
    and `quit_confirm_screen` at `0x219ec`, and `race_lap_complete` at
    `0x19678`, and `championship_screen_init` at `0x2c7a8`, and
    `race_intro_update` at `0x20d20`, and `race_session_run` at `0x1fd70`, and
    `traffic_object_link` at `0x1ef68`, and `collision_cell_test` at `0x11ccc`,
    and `race_simulation_update` at `0x2003c`, and `race_finish_update` at
    `0x21058`, and `music_load` at `0x2fcec`, and `lzw_bit_read` at `0x4d844`,
    and `car_select_update` at `0x2cb20`, and `matrix_compose` at `0x82258`,
    and `sound_range_update` at `0x830c8`, and `sound_mix_prepare` at
    `0x8aa60`, and `radar_world_draw` at `0x1057c`, and `video_copy` at
    `0x8beb8`, and `player_lap_progress_update` at `0x194a0`, and
    `text_measure` at `0x254a8`, and `traffic_step` at `0x1eae0`, and
    `opponent_curve_eval` at `0x22378`, and `sound_event_render` at
    `0x836ac`, and `func_1e7b4` at `0x1e7b4`, and
    `object_revolution_matrix` at `0x1d55c`, and
    `championship_result_apply` at `0x29bac`, and
    `quad_point_test` at `0x1c13c`, and
    `player_car_spin_update` at `0x188b8`, and
    `unr_file_load` at `0x4c98c`, and
    `gauge_marker_draw` at `0x2392c`, and
    `player_car_wheel_effect_start` at `0x19828`, and
    `game_mode_100_start` at `0x12f50`, and
    `player_brake_update` at `0x16150`, and
    `stream_read_text` at `0x4c695`, and
    `race_view_reset` at `0x13580`, and
    `race_clock_update` at `0x18a14`, and
    `font_load` at `0x25658`, and
    `background_scale` at `0x83ca8`, and
    `text_draw` at `0x25020`, and
    `sound_range_reset` at `0x82e0c`, and
    `spline_table_load` at `0x14fb8`, and
    `path_keyframe_append` at `0x231f0`, and
    `race_position_update` at `0x20428`, and
    `replay_load` at `0x1b840`, and
    `material_load` at `0x4cd9c`, and
    `terrain_contact_update` at `0x1cbac`, and
    `player_car_wheel_effect_update` at `0x19980`, and
    `player_segment_update` at `0x11f98`, and
    `sound_source_frame_select` at `0x8b1d4`, and
    `body_point_collision_detect` at `0x11e74`, and
    `championship_record_select` at `0x293a8`, and
    `sla_marker_check` at `0x18ba8`, and
    `lzw_block` at `0x4d4c4`, and
    `sound_voice_setup` at `0x8adac`, and
    `traffic_push_response` at `0x17b54`, and
    `camera_project` at `0x82c14`
    are done;
    the result is thirty-two verified modules, one matching module, and two
    hundred and twenty open rebuilds).
    the result is thirty verified modules, one matching module, and two
    hundred and eighty open rebuilds).
13. Enforce the byte gate (in progress: `run.py --strict` accepts only the
    exact-bytes verdict and the relocation-only verdict, `store.py check`
    validates every record against the JSON Schema contracts, and stage 11
    compares the rebuilt whole image with `tools/rebuild/image_compare.py` when
    the image exists).
14. Compare function bodies with the relocation-aware oracle (done:
    `tools/rebuild/oracle.py` masks the fixup slots and the direct branch
    targets, `free` and `exit` pass `--strict`, and a reordered or shape-only
    sequence fails).
15. Move the build and run substrate to DOSker (designed; the design is in
    `docs/explanation/dosker-integration.md`. It declares the V2, 10.0a, run,
    and image environments in Doskerfiles and keeps the harness interface. The
    migration identity run passed: 251 modules built, 252 identity checks, no
    verdict or gate difference, and 37 byte-count-only diagnostics. The
    behavior run passed too: 250 baselines, no verdict difference. The
    substrate implementation is in progress: the Dosker build backend, the V2
    and 10.0a toolchain volumes, the screamer-run:1 image, and the DOS/4G 2.01a
    FreeDOS behavior run are in place. The whole-image link plan
    (`tools/rebuild/link.json`), the build check, and the coverage report are
    in place; the report names the remaining unmodeled gaps and does not claim a
    pass. The heap and memory cluster resolves through the `memory_runtime`
    compatibility module, the startup and run-time cluster resolves through
    `startup_runtime`, the input cluster resolves through `input_runtime`, the
    sound and music cluster resolves through `sound_runtime`, the race and
    game-flow cluster resolves through `game_runtime`, the objects and physics
    cluster resolves through `physics_runtime`, the misc and unnamed cluster
    resolves through `misc_runtime`, the render and video cluster resolves
    through `render_runtime`, the files and streams cluster resolves through
    `files_runtime`, the global data cluster resolves through `data_runtime`,
    the compiler data-label cluster resolves through `data_labels_runtime`, the
    compiler and run-time labels resolve through `compiler_runtime`, and the
    format engine resolves through the rebuilt `formatter`; the whole image now
    links and the format path works.  The 10.0a Dosker backend, the
    `__cnvs2d`/EFG stub, the unmodeled code and data regions, and a
    byte-identical image remain).

